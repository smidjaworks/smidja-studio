// Choosing a folder or a file on disk, everywhere one is asked for: the path to type or paste, and
// in the desktop window choose… (choose files… where it picks a file), which opens the system's own
// file window (lib/shell_pick.ts) with its pinned folders, drives and search. Every file-open goes
// through that window (dialogs canvas 2026-12-19); the page draws no folder list of its own, so in
// a browser the path is typed. The open dialog and the sources pick a folder, the pipelines a
// workflow, the frame import a folder of images or a video, the exports a folder to write into;
// `pick` says which. What is done with the choice is the caller's own button, in its dialog's foot.

import type { ComponentChildren, JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { t, tw, w } from "../lib/i18n.js";
import { inDesktopWindow } from "../lib/shell.js";
import { pickPath } from "../lib/shell_pick.js";
import { programFiles } from "../lib/system.js";
import { Captioned, TextField } from "../ui/fields.js";

// What is picked: a folder, a ComfyUI workflow, a video, or an image editor's program.
type BrowsePick = "folder" | "workflow" | "video" | "program";
// A path held in the caller's own state.
type BoundPath = { value: string; onChange: (path: string) => void };

export type Folder = { pick: BrowsePick; path: string; setPath: (text: string) => void };

// The path being chosen. `bound` ({ value, onChange }) keeps it in the caller's own state instead
// (an export's remembered folder), so typing and picking land there.
export function useFolder(pick: BrowsePick, bound: BoundPath | null = null): Folder {
  const [ownPath, setOwnPath] = useState("");
  return { pick, path: bound ? bound.value : ownPath, setPath: bound ? bound.onChange : setOwnPath };
}

// The files each pick takes, and what they are called in the system window's filter.
const FILES: Partial<Record<BrowsePick, { files: () => string[]; kind: string }>> = {
  workflow: { files: () => ["json"], kind: w("workflows") },
  video: { files: () => ["avi", "m4v", "mkv", "mov", "mp4", "webm"], kind: w("videos") },
  program: { files: programFiles, kind: w("programs") },
};

// Asks the system's window for what `folder` picks, opened at the path shown; a cancel changes nothing.
async function pickInWindow(folder: Folder, title: string, onFile: ((path: string) => void) | null): Promise<void> {
  const taken = FILES[folder.pick];
  const path = await pickPath({ title, start: folder.path, ...(taken && { files: taken.files(), kind: tw(taken.kind) }) });
  if (!path) return;
  folder.setPath(path);
  if (taken && onFile) onFile(path);
}

type FolderFieldProps = {
  folder: Folder;
  label?: string | null;
  name?: string | null;
  hint?: ComponentChildren;
  open?: boolean;
  onFile?: ((path: string) => void) | null;
  onEnter?: ((path: string) => void) | null;
};

// `folder` is useFolder's. `label` names the field, `hint` says what the folder is for; `name`
// names the path's input where the caller draws the caption (a settings row). In the desktop window
// choose… asks the system's window, and `open` asks it at once (where choosing is the dialog's whole
// job); a file picked there calls `onFile(path)`. Enter in the field calls `onEnter(path)`.
export function FolderField({ folder, label = null, name = null, hint = null, open = false, onFile = null, onEnter = null }: FolderFieldProps): JSX.Element {
  const isSystem = inDesktopWindow();
  const askSystem = () => pickInWindow(folder, label || name || t("choose…"), onFile);
  useEffect(() => { if (isSystem && open) void askSystem(); }, []);
  const bar = (
    <div class="browse-bar">
      <TextField bare label={label || name || t("path")} title={t("type or paste a path")}
        value={folder.path} placeholder={isSystem ? t("paste a path, or choose one") : t("type or paste a path")}
        onInput={(event) => folder.setPath(event.currentTarget.value)}
        onEnter={onEnter ? (event) => onEnter((event.currentTarget as HTMLInputElement).value) : undefined} />
      {isSystem && <button type="button" class="btn tonal" onClick={() => void askSystem()}>
        {folder.pick === "folder" ? t("choose…") : t("choose files…")}</button>}
    </div>
  );
  return (
    <div class="folder-field">
      {label ? <Captioned label={label} className="field">{bar}</Captioned> : bar}
      {hint && <span class="hint">{hint}</span>}
    </div>
  );
}
