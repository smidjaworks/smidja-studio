// Settings › LLM › forges (TODO 2026-11-20, item 1): the target models prompts are written for, each
// a forge (prompt-forge's rules for one model, a Markdown file). The built-in ones are listed as
// they are; an imported one carries an "imported" mark and a remove. "import forge…" takes a .md
// file, which the server reads first: its id, name, kind and rules are shown read-only, and only
// "add forge" keeps it (lib/target_models.ts, POST /forges/check then /forges/import).

import type { JSX } from "preact";
import { useRef, useState } from "../../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { useAction } from "../../ui/action.js";
import { useBanner } from "../../ui/banner.js";
import { Facts } from "../../ui/facts.js";
import { TextArea } from "../../ui/fields.js";
import { ListRow, ListRows } from "../../ui/list_row.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { addForge, checkForge, removeForge, useForges } from "../../lib/target_models.js";
import type { Forge, ForgePreview } from "../../lib/target_models.js";
import { t, tw } from "../../lib/i18n.js";

type Read = { file: File; forge: ForgePreview };

// One forge: its name, an "imported" mark on one the person added, what it writes, its id; and
// for an imported one, remove….
function ForgeRow({ forge, onRemove }: { forge: Forge; onRemove: (forge: Forge) => void }): JSX.Element {
  return (
    <ListRow name={forge.name} kind={forge.imported ? t("imported") : null} line={tw(forge.description)} what={forge.id}>
      {forge.imported && <button type="button" class="btn text small" aria-label={t("remove {name}", { name: forge.name })}
        onClick={() => onRemove(forge)}>{t("remove…")}</button>}
    </ListRow>
  );
}

// The file chooser behind "import forge…": a chosen file is read by the server, and what it holds
// comes back for the preview; a file that is no forge says why in a banner.
function useForgeFile(onRead: (read: Read) => void) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const showBanner = useBanner();
  const take = (file: File | undefined) => {
    if (!file) return;
    checkForge(file).then((forge) => onRead({ file, forge })).catch((error) => showBanner.error(error));
  };
  const input = <input ref={inputRef} type="file" accept=".md,text/markdown" hidden aria-label={t("a forge file to import")}
    onChange={(event) => { take(event.currentTarget.files?.[0]); event.currentTarget.value = ""; }} />;
  return { input, choose: () => inputRef.current?.click() };
}

// What a forge file holds, read-only, before it is kept: "add forge" keeps it, "cancel" does not.
function ForgePreviewDialog({ read, onClose }: { read: Read; onClose: () => void }): JSX.Element {
  const { forge, file } = read;
  const showBanner = useBanner();
  const { busy, problem, run } = useAction({ inline: true });
  const add = () => run(() => addForge(file), { onDone: (kept) => {
    showBanner.done(t("added the forge {name}", { name: kept.name }));
    onClose();
  } });
  const title = t("add the forge {name}?", { name: forge.name });
  return (
    <Dialog size="medium" label={title} locked={busy} onClose={onClose}>
      <DialogHeader title={title} onClose={onClose} />
      <div class="dialog-body">
        <Facts items={[[t("id"), forge.id, { mono: true }], [t("name"), forge.name], [t("kind"), forge.kind],
          [t("what it writes"), forge.description, { wide: true }]]} />
        <TextArea label={t("its rules")} value={forge.contract} rows={14} readOnly
          hint={t("sent to the writer's model before every batch; the reply's shape stays the workbench's own")} />
        <DialogError error={problem} />
      </div>
      <div class="dialog-footer">
        <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={busy} onClick={add}>{t("add forge")}</button>
      </div>
    </Dialog>
  );
}

// The setting's control: every forge, "import forge…", and the preview or remove asked about.
export function ForgesControl(): JSX.Element {
  const forges = useForges();
  const [read, setRead] = useState<Read | null>(null);
  const [removing, setRemoving] = useState<Forge | null>(null);
  const file = useForgeFile(setRead);
  return (
    <>
      <ListRows label={t("forges")}>{forges.map((forge) => <ForgeRow key={forge.id} forge={forge} onRemove={setRemoving} />)}</ListRows>
      <button type="button" class="btn small text" title={t("a .md file: TOML front matter between +++ lines, then the rules")}
        onClick={file.choose}>{t("import forge…")}</button>
      {file.input}
      {read && <ForgePreviewDialog read={read} onClose={() => setRead(null)} />}
      {removing && <RemoveDialog what={removing.name} kind={t("forge")} stays={t("prompts written for it keep their words")}
        onConfirm={() => removeForge(removing.id)} onClose={() => setRemoving(null)} />}
    </>
  );
}
