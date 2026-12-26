// "Export" on a selection (approved 2026-12-19, D10 as A): a menu, not a dialog. A zip downloads at
// once; "copy to a folder…" opens the system's folder window in the desktop window (lib/shell_pick.ts),
// and in a browser a small dialog where the path is typed; only "contact sheet…" asks
// (shared/contact_sheet.tsx). The menu's rows are `exportMenu`; the caller does the work and says
// what happened. ConflictChoice is the game exports' question, kept here.

import type { JSX } from "preact";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { FormRow, FormRows } from "../ui/form_rows.js";
import { Segmented } from "../ui/toggles.js";
import { Captioned } from "../ui/fields.js";
import { IconDownload, IconFolder, IconGrid } from "../ui/icons.js";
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
    ...(canContact ? [{ id: "contact", label: t("contact sheet…"), desc: t("one picture of them all, in a grid or by height"), icon: <IconGrid size="md" /> }] : []),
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
  const where = useFolder("folder");
  const { busy, problem, run } = useAction({ inline: true });
  const title = tn(count, "copy {n} image to a folder", "copy {n} images to a folder");
  const handleCopy = () => run(() => onFolder(where.path.trim()), { onDone: (answer) => answer !== false && onClose() });
  return (
    <Dialog size="rows" label={title} locked={busy} onClose={onClose}>
      <DialogHeader title={title} onClose={onClose} />
      <FormRows>
        <FormRow label={t("folder")} hint={t("made if missing; nothing there is overwritten")} wide>
          <FolderField folder={where} name={t("folder")} />
        </FormRow>
        <DialogError error={problem} />
      </FormRows>
      <DialogFoot outcome={t("the images and a manifest.json")} onCancel={onClose} commit={t("copy")} onCommit={handleCopy}
        disabled={!where.path.trim()} busy={busy} />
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
