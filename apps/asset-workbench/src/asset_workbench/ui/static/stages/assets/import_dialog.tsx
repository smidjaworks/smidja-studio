// The list of files before an import (import canvas 2026-11-15, 1B; settings › assets, *list the
// files first*): each file with what will become of it (new, already in assets, or why it is
// left out), tags for all of them, and how many will come in. Nothing is taken until *import N*.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { errorText, t } from "../../lib/i18n.js";
import { bytesText, sizeText } from "../../lib/format.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { TextField } from "../../ui/fields.js";
import { FileRow, FileRows } from "../../ui/file_row.js";
import { isPicture, refusalWord, tagsOf } from "./import_model.js";
import type { ImportedFile, KindId } from "./import_model.js";
import { sendFiles } from "./use_import.js";

// What the server says each file would become, asked once as the dialog opens; null while it is asked.
function useChecked(files: File[], kinds: KindId[], onError: (error: unknown) => void): ImportedFile[] | null {
  const [checked, setChecked] = useState<ImportedFile[] | null>(null);
  useEffect(() => {
    let isOpen = true;
    sendFiles(files, kinds, api.assets.checkImport)
      .then((answers) => { if (isOpen) setChecked(answers); })
      .catch((error) => { if (isOpen) onError(error); });
    return () => { isOpen = false; };
  }, [files]);
  return checked;
}

// A picture file's own URL to draw it by, let go as the row goes; none for a file that is no picture.
function usePictureUrl(file: File): string | null {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!isPicture(file)) return undefined;
    const made = URL.createObjectURL(file);
    setUrl(made);
    return () => URL.revokeObjectURL(made);
  }, [file]);
  return url;
}

// What will become of a file: new, already held, or left out and why.
function ImportState({ answer }: { answer: ImportedFile | undefined }): JSX.Element {
  if (!answer) return <span class="hint">{t("checking…")}</span>;
  if (answer.outcome === "new") return <span class="hint">{t("new")}</span>;
  if (answer.outcome === "held") return <span class="badge">{t("already in assets")}</span>;
  return <span class="badge warn" title={errorText(answer.error)}>{refusalWord(answer.error)}</span>;
}

function ImportRow({ file, answer }: { file: File; answer: ImportedFile | undefined }): JSX.Element {
  const picture = usePictureUrl(file);
  const [size, setSize] = useState("");
  return (
    <FileRow name={file.name} facts={[size, bytesText(file.size)].filter(Boolean).join(" · ")} picture={picture}
      off={!!answer && answer.outcome !== "new"} onPicture={(image) => setSize(sizeText(image.naturalWidth, image.naturalHeight))}>
      <ImportState answer={answer} />
    </FileRow>
  );
}

type ImportDialogProps = {
  files: File[];
  kinds: KindId[];
  onImport: (files: File[], tags: string[]) => Promise<void>;
  onError: (error: unknown) => void;
  onClose: () => void;
};

export function ImportDialog({ files, kinds, onImport, onError, onClose }: ImportDialogProps): JSX.Element {
  const checked = useChecked(files, kinds, (error) => { onError(error); onClose(); });
  const [tags, setTags] = useState("");
  const [isBusy, setBusy] = useState(false);
  const fresh = files.filter((_, at) => checked?.[at]?.outcome === "new");
  const run = (): void => { setBusy(true); void onImport(fresh, tagsOf(tags)).finally(onClose); };
  return (
    <Dialog label={t("import into assets")} onClose={onClose} locked={isBusy} size="form" className="import-dialog">
      <DialogHeader title={t("import into assets")} onClose={onClose} />
      <div class="dialog-body">
        <FileRows label={t("files to import")}>
          {files.map((file, at) => <ImportRow key={at + ":" + file.name} file={file} answer={checked?.[at]} />)}
        </FileRows>
        <TextField label={t("tags for all of them, optional")} value={tags}
          onInput={(event) => setTags(event.currentTarget.value)} onEnter={() => { if (fresh.length && !isBusy) run(); }} />
      </div>
      <div class="dialog-footer">
        <span class="hint grow">{checked
          ? t("{n} of {total} will be imported and kept", { n: fresh.length, total: files.length }) : t("checking the files…")}</span>
        <button type="button" class="btn text" disabled={isBusy} onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={fresh.length === 0 || isBusy} aria-busy={isBusy} onClick={run}>
          {isBusy ? t("importing…") : t("import {n}", { n: fresh.length })}</button>
      </div>
    </Dialog>
  );
}
