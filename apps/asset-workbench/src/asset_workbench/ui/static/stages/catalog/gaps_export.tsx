// The catalog's hand-off for an artist (opened from the gaps and the coverage): what it holds, how it
// is grouped, which part of the catalog, and a preview of the file before it is downloaded.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { useAction } from "../../ui/action.js";
import { useBanner } from "../../ui/banner.js";
import { Segmented } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { OptionCards } from "../../ui/options.js";
import type { OptionCard } from "../../ui/options.js";
import { copyText, saveBlob } from "../../lib/download.js";
import * as api from "../../lib/api.js";
import { useAnswer } from "../../lib/hooks.js";
import { Captioned } from "../../ui/fields.js";
import { Loading } from "../../ui/empty.js";
import type { CatalogData } from "./state.js";
import { t } from "../../lib/i18n.js";

// The scopes the list and the export both offer: the whole catalog, one character, one area, the assets.
export function scopeOptions(data: CatalogData): Choice[] {
  return [
    { value: "project", label: t("whole catalog") },
    ...data.characters.map((c) => ({ value: `character:${c.id}`, label: c.name, detail: t("character") })),
    ...data.areas.map((a) => ({ value: `area:${a.id}`, label: a.name, detail: t("area") })),
    ...(data.assets.length ? [{ value: "assets", label: t("assets") }] : []),
  ];
}

// The two formats as cards, each with a line on what its file is (dialog consistency canvas
// 2026-11-18, 4A). The names are proper names.
const formatCards = (): OptionCard[] => [
  { id: "md", title: "Markdown", body: t("a page to read, a table for each group") },
  { id: "csv", title: "CSV", body: t("a row for each missing thing, for a spreadsheet") },
];

type ChoiceFieldProps = { label: string; value: string; options: Segment[]; onChange: (value: string) => void };

function ChoiceField({ label, value, options, onChange }: ChoiceFieldProps): JSX.Element {
  return (
    <Captioned label={label}>
      <Segmented wide label={label} value={value} options={options} onChange={onChange} /></Captioned>
  );
}

type ExportCatalogProps = { data: CatalogData; scope?: string; onClose: () => void };

// The hand-off for an artist, with a preview of the file before it is downloaded.
export function ExportCatalog({ data, scope: start = "project", onClose }: ExportCatalogProps): JSX.Element {
  const showBanner = useBanner();
  const [format, setFormat] = useState("md");
  const [group, setGroup] = useState("character");
  const [include, setInclude] = useState("gaps");
  const [scope, setScope] = useState(start);
  const params = { format, group, include, scope };
  const [preview] = useAnswer(() => api.catalog.exportFile(params).then((blob) => blob.text()),
    [format, group, include, scope], { empty: "", onError: (e) => showBanner.error(e) });
  const action = useAction({ inline: true });
  const download = () => action.run(() => api.catalog.exportFile(params), { onDone: (blob) => { saveBlob(blob, `hand-off.${format}`); onClose(); } });
  const copy = async () =>
    ((await copyText(preview || "")) ? showBanner.done(t("copied")) : showBanner.error(t("could not copy")));
  return (
    <Dialog size="medium" label={t("hand-off for the artist")} onClose={onClose}>
      <DialogHeader title={t("hand-off for the artist")} onClose={onClose} />
      <div class="dialog-body cat-export">
        <Captioned label={t("format")}>
          <OptionCards label={t("format")} columns={2} options={formatCards()} value={format} onChange={setFormat} /></Captioned>
        <div class="cat-grid2">
          <ChoiceField label={t("group by")} value={group} options={[["character", t("character")], ["area", t("area")], ["none", t("none")]]} onChange={setGroup} />
          <ChoiceField label={t("include")} value={include} options={[["gaps", t("gaps only")], ["all", t("everything")]]} onChange={setInclude} />
          <Captioned label={t("scope")}>
            <SelectBox label={t("export scope")} value={scope} options={scopeOptions(data)} onChange={(e) => setScope(e.currentTarget.value)} /></Captioned>
        </div>
        <Captioned label={t("preview")}>
          {preview === null ? <Loading slot className="cat-preview">{t("reading the preview…")}</Loading>
            : <pre class="cat-preview" aria-label={t("preview")}>{preview}</pre>}</Captioned>
        <DialogError error={action.problem} />
      </div>
      <div class="dialog-footer">
        <span class="grow"></span>
        <button type="button" class="btn text" onClick={onClose}>{t("close")}</button>
        <button type="button" class="btn tonal" disabled={!preview} onClick={copy}>{t("copy")}</button>
        <button type="button" class="btn filled" disabled={action.busy} onClick={download}>{t("download .{format}", { format })}</button>
      </div>
    </Dialog>
  );
}
