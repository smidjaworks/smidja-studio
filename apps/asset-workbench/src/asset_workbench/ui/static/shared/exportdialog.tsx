// "Export": where a chosen set of images goes. A zip to download, a copy into a
// folder on this computer, a contact sheet (when the caller can make one), or on to
// the build half, as chips with one hint for the way chosen (desktop look canvas 2026-12-04, G). It
// chooses and reports; the caller does the work and says what happened.

import type { JSX } from "preact";
import { ChipGroup } from "../ui/chip.js";
import { useState } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { Segmented } from "../ui/toggles.js";
import { Captioned, NumberField } from "../ui/fields.js";
import { usePref } from "../lib/prefs.js";
import { useAction } from "../ui/action.js";
import { FolderField, useFolder } from "./folder_browser.js";
import { t, tn } from "../lib/i18n.js";

type WayId = "zip" | "folder" | "contact" | "build";

const WAYS: { id: WayId; title: string; body: string }[] = [
  { id: "zip", title: t("download a zip"), body: t("the images and a manifest.json with prompt, seed, star and tags") },
  { id: "folder", title: t("copy to a folder"), body: t("the same files and manifest, written to a folder on this computer") },
  { id: "contact", title: t("contact sheet (PNG)"), body: t("one image with them in a grid, each with its prompt and seed under it") },
  { id: "build", title: t("build sprites"), body: t("makes a frame set and opens pick") },
];

const captions = (): Segment[] => [["prompt", t("prompt + seed")], ["seed", t("seed only")], ["none", t("nothing")]];

// The contact sheet's knobs as typed (the fields hand back text), and as the caller gets them.
type ContactKnobs = { columns: number | string; tile: number | string; caption: string };
export type ContactSheet = { columns: number; tile: number; caption: string };

const isContactKnobs = (value: unknown): boolean =>
  !!value && typeof value === "object" && "columns" in value && "tile" in value && "caption" in value;
const contactFits = (knobs: ContactKnobs): boolean => Number(knobs.columns) >= 1 && Number(knobs.columns) <= 12
  && Number(knobs.tile) >= 64 && Number(knobs.tile) <= 1024;

type ContactFieldsProps = { knobs: ContactKnobs; onChange: (knobs: ContactKnobs) => void };

// The contact sheet's settings: how many across, how big a tile, what goes underneath.
function ContactFields({ knobs, onChange }: ContactFieldsProps): JSX.Element {
  return (
    <div class="export-contact">
      <NumberField label={t("columns")} min="1" max="12" value={knobs.columns}
        onInput={(event) => onChange({ ...knobs, columns: event.currentTarget.value })} />
      <NumberField label={t("tile")} unit="px" min="64" max="1024" step="32" value={knobs.tile}
        onInput={(event) => onChange({ ...knobs, tile: event.currentTarget.value })} />
      <Captioned label={t("under each")}>
        <Segmented label={t("under each")} value={knobs.caption} options={captions()}
          onChange={(caption: string) => onChange({ ...knobs, caption })} /></Captioned>
    </div>
  );
}

type Conflicts = "keep" | "replace";
type ConflictChoiceProps = { keep: string; value: Conflicts; onChange: (value: Conflicts) => void };

// What to do with a file changed in a game's folder since the workbench wrote it: keep it or replace
// it, under one caption (dialog consistency canvas 2026-11-18, 4A). `keep` names the copy kept
// ("keep Godot's", "keep the game's"). The level and the game export ask the same.
export function ConflictChoice({ keep, value, onChange }: ConflictChoiceProps): JSX.Element {
  const label = t("files changed since the workbench wrote them");
  return (
    <Captioned label={label}>
      <Segmented label={label} value={value} options={[["keep", keep], ["replace", t("replace")]]} onChange={onChange} /></Captioned>
  );
}

const YES: Record<WayId, string> = {
  zip: t("download zip"), folder: t("copy to folder"), contact: t("download contact sheet"), build: t("build sprites →"),
};

type ExportDialogProps = {
  count: number;
  onClose: () => void;
  onZip: () => unknown;
  onFolder: (folder: string) => unknown;
  onBuild?: (() => unknown) | null;
  onContact?: ((sheet: ContactSheet) => unknown) | null;
};

export function ExportDialog({ count, onClose, onZip, onFolder, onBuild, onContact }: ExportDialogProps): JSX.Element {
  const [chosenWay, setWay] = usePref("export.way", "zip", { valid: (way: unknown) => WAYS.some(({ id }) => id === way) });
  const [folder, setFolder] = useState("");
  const where = useFolder("folder", { value: folder, onChange: setFolder });
  const { busy, problem, run } = useAction({ inline: true });
  const [contact, setContact] = usePref<ContactKnobs>("export.contact", { columns: 4, tile: 256, caption: "prompt" }, { valid: isContactKnobs });
  const ways = WAYS.filter((way) => (way.id !== "build" || onBuild) && (way.id !== "contact" || onContact));
  // A way remembered from where it was offered may not be offered here.
  const way: WayId = ways.some((offered) => offered.id === chosenWay) ? (chosenWay as WayId) : "zip";
  const chosen = ways.find((offered) => offered.id === way)!; // `way` is one of `ways`

  // Each way closes the dialog itself on success (or the caller does, for build);
  // on failure it stays open and says why, so the folder typed is not lost.
  const handleExport = () =>
    run(() => (way === "zip" ? onZip() : way === "folder" ? onFolder(folder)
      : way === "contact" ? onContact!({ ...contact, columns: Number(contact.columns), tile: Number(contact.tile) })
      : onBuild!()), { onDone: (answer) => answer !== false && onClose() });

  return (
    <Dialog size="form" label={tn(count, "export {n} image", "export {n} images")} locked={busy} onClose={onClose}>
      <DialogHeader title={tn(count, "export {n} image", "export {n} images")} onClose={onClose} />
      <div class="dialog-body form-col">
        <Captioned label={t("how to export")}>
          <ChipGroup className="handoff-choices" label={t("how to export")} value={way} onChange={setWay}
            options={ways.map((offered) => [offered.id, offered.title])} />
          <span class="hint">{chosen.body}</span></Captioned>
        {way === "folder" && <FolderField folder={where} label={t("folder")}
          hint={t("A folder that does not exist is made. A file already there keeps its name and the new one gets a number, so exporting twice loses nothing.")} />}
        {way === "contact" && <ContactFields knobs={contact} onChange={setContact} />}
        <DialogError error={problem} />
      </div>
      <div class="dialog-footer">
        <button class="btn text" onClick={onClose}>{t("cancel")}</button>
        <button class="btn filled" disabled={busy || (way === "folder" && !folder.trim()) || (way === "contact" && !contactFits(contact))} aria-busy={busy}
          onClick={handleExport}>
          {YES[way]}</button>
      </div>
    </Dialog>
  );
}
