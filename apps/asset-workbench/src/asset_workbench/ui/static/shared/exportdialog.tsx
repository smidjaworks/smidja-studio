// "Export" on a selection (approved 2026-12-19, D10 as A): a menu, not a dialog. A zip downloads at
// once; "copy to a folder…" opens the system's folder window in the desktop window (lib/shell_pick.ts),
// and in a browser a small dialog where the path is typed; only "contact sheet…" asks, for its
// columns, tile and what goes under each. The menu's rows are `exportMenu`; the caller does the
// work and says what happened. ConflictChoice is the game exports' question, kept here.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { FormRow, FormRows } from "../ui/form_rows.js";
import { Segmented } from "../ui/toggles.js";
import { Captioned, NumberField } from "../ui/fields.js";
import { IconDownload, IconFolder, IconGrid } from "../ui/icons.js";
import { usePref } from "../lib/prefs.js";
import { useAction } from "../ui/action.js";
import { inDesktopWindow } from "../lib/shell.js";
import { pickPath } from "../lib/shell_pick.js";
import { FolderField, useFolder } from "./folder_browser.js";
import { t, tn } from "../lib/i18n.js";

export type ExportWay = "zip" | "folder" | "contact";

// The menu's rows: a contact sheet only where the caller can draw one.
export function exportMenu(canContact: boolean): MenuItem[] {
  return [
    { id: "zip", label: t("download a zip"), desc: t("the images and a manifest.json"), icon: <IconDownload size="md" /> },
    { id: "folder", label: t("copy to a folder…"), desc: t("the same files, where you choose"), icon: <IconFolder size="md" /> },
    ...(canContact ? [{ id: "contact", label: t("contact sheet…"), desc: t("one picture with them in a grid"), icon: <IconGrid size="md" /> }] : []),
  ];
}

// The folder to copy into: the system's own window in the desktop window, null when it was
// cancelled; `undefined` in a browser, where the caller asks for a typed path (FolderDialog).
export function pickExportFolder(): Promise<string | null> | undefined {
  return inDesktopWindow() ? pickPath({ title: t("copy to a folder") }) : undefined;
}

type FolderDialogProps = { count: number; onClose: () => void; onFolder: (folder: string) => unknown };

// In a browser: the folder typed or pasted, then copied into.
export function FolderDialog({ count, onClose, onFolder }: FolderDialogProps): JSX.Element {
  const [folder, setFolder] = useState("");
  const where = useFolder("folder", { value: folder, onChange: setFolder });
  const { busy, problem, run } = useAction({ inline: true });
  const title = tn(count, "copy {n} image to a folder", "copy {n} images to a folder");
  const handleCopy = () => run(() => onFolder(folder.trim()), { onDone: (answer) => answer !== false && onClose() });
  return (
    <Dialog size="rows" label={title} locked={busy} onClose={onClose}>
      <DialogHeader title={title} onClose={onClose} />
      <div class="dialog-body form-col">
        <FolderField folder={where} label={t("folder")}
          hint={t("A folder that does not exist is made. A file already there keeps its name and the new one gets a number, so exporting twice loses nothing.")} />
        <DialogError error={problem} />
      </div>
      <DialogFoot outcome={t("the images and a manifest.json")} onCancel={onClose} commit={t("copy")} onCommit={handleCopy}
        disabled={!folder.trim()} busy={busy} />
    </Dialog>
  );
}

const captions = (): Segment[] => [["prompt", t("prompt + seed")], ["seed", t("seed only")], ["none", t("nothing")]];

// The contact sheet's knobs as typed (the fields hand back text), and as the caller gets them.
type ContactKnobs = { columns: number | string; tile: number | string; caption: string };
export type ContactSheet = { columns: number; tile: number; caption: string };

const isContactKnobs = (value: unknown): boolean =>
  !!value && typeof value === "object" && "columns" in value && "tile" in value && "caption" in value;
const contactFits = (knobs: ContactKnobs): boolean => Number(knobs.columns) >= 1 && Number(knobs.columns) <= 12
  && Number(knobs.tile) >= 64 && Number(knobs.tile) <= 1024;

type ContactRowsProps = { knobs: ContactKnobs; onChange: (knobs: ContactKnobs) => void };

// The contact sheet's rows: how many across, how big a tile, what goes underneath. The row names a
// number; its field keeps the name for the reader only (.set-knob, as the settings' knobs).
function ContactRows({ knobs, onChange }: ContactRowsProps): JSX.Element {
  return (
    <FormRows>
      <FormRow label={t("columns")} hint={t("how many across, 1 to 12")}>
        <span class="set-knob"><NumberField hideLabel label={t("columns")} min="1" max="12" value={knobs.columns}
          onInput={(event) => onChange({ ...knobs, columns: event.currentTarget.value })} /></span></FormRow>
      <FormRow label={t("tile")} hint={t("the size of each picture")}>
        <span class="set-knob"><NumberField hideLabel label={t("tile")} unit="px" min="64" max="1024" step="32" value={knobs.tile}
          onInput={(event) => onChange({ ...knobs, tile: event.currentTarget.value })} /></span></FormRow>
      <FormRow label={t("under each")}>
        <Segmented label={t("under each")} value={knobs.caption} options={captions()}
          onChange={(caption: string) => onChange({ ...knobs, caption })} /></FormRow>
    </FormRows>
  );
}

type ContactSheetDialogProps = { count: number; onClose: () => void; onContact: (sheet: ContactSheet) => unknown };

// The one export that asks: a contact sheet's columns, tile and captions, then one PNG downloaded.
// It closes itself once the sheet is saved; on a refusal it stays open and says why.
export function ContactSheetDialog({ count, onClose, onContact }: ContactSheetDialogProps): JSX.Element {
  const { busy, problem, run } = useAction({ inline: true });
  const [contact, setContact] = usePref<ContactKnobs>("export.contact", { columns: 4, tile: 256, caption: "prompt" }, { valid: isContactKnobs });
  const handleSave = () => run(() => onContact({ ...contact, columns: Number(contact.columns), tile: Number(contact.tile) }),
    { onDone: (answer) => answer !== false && onClose() });
  return (
    <Dialog size="rows" label={tn(count, "export {n} image", "export {n} images")} locked={busy} onClose={onClose}>
      <DialogHeader title={tn(count, "contact sheet of {n} image", "contact sheet of {n} images")} onClose={onClose} />
      <ContactRows knobs={contact} onChange={setContact} />
      {problem && <div class="dialog-body"><DialogError error={problem} /></div>}
      <DialogFoot outcome={t("one PNG, downloaded")} onCancel={onClose} commit={t("download the sheet")} onCommit={handleSave}
        disabled={!contactFits(contact)} busy={busy} />
    </Dialog>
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
