// Choosing a folder or a file on disk, everywhere one is asked for (UI consistency canvas
// 2026-10-26, board 2 A): the path to type or paste (Enter goes there), choose… (choose files… where
// it picks a file) to open the list
// under it, whose first row goes up one folder. The open dialog and the sources pick a folder,
// the pipelines a workflow, the frame import a folder of images or a video, the exports a folder
// to write into; `pick` says which, and the server lists only what fits (/browse). What is done
// with the choice is the caller's own button, in its dialog's foot.
// In the desktop window there is no list: choose… is the system's own file window
// (lib/shell_pick.ts), with its pinned folders, drives and search (dialogs canvas 2026-12-17).

import type { ComponentChildren, JSX } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { t, tw, w } from "../lib/i18n.js";
import { inDesktopWindow } from "../lib/shell.js";
import { pickPath } from "../lib/shell_pick.js";
import { useBanner } from "../ui/banner.js";
import { IconArrowUp, IconFolder } from "../ui/icons.js";
import type { IconProps } from "../ui/icons.js";
import { TextField } from "../ui/fields.js";

// What /browse lists under a folder, and what it may pick there.
export type BrowseListing = Answer<"browseFolder">;
export type BrowseEntry = BrowseListing["entries"][number];
export type BrowsePick = NonNullable<Parameters<typeof api.browse>[1]>;
// A path held in the caller's own state.
export type BoundPath = { value: string; onChange: (path: string) => void };

// The folder the workbench keeps a game's own state in (projectdir.DIRNAME).
const WORKBENCH_DIR = ".asset-workbench";

// Whether the folder listed is one the workbench has worked in.
export const isWorkedIn = (entries: ReadonlyArray<BrowseEntry>): boolean =>
  entries.some((entry) => entry.kind === "dir" && entry.name === WORKBENCH_DIR);

export type Folder = {
  pick: BrowsePick;
  path: string;
  setPath: (text: string) => void;
  touch: () => void;
  parent: string | null;
  entries: BrowseEntry[];
  browse: (target?: string | null) => Promise<void>;
  start: () => void;
  started: () => boolean;
  listed: () => boolean;
};

// The folder being shown and how to move. Only the newest listing counts: an older one landing
// late would put the path back, and typing counts as newer, so a listing in flight never wipes
// what was typed. Nor does it write the path once the field was entered (`touch`, on focus) after
// it was asked: rewriting the value under a caret drops the selection, and what is typed next
// lands after the listing's path. It still fills the list. `browse()` with no path starts where
// the server says (the project, or home); `start()` does that only while nothing has been typed
// or asked yet, for a caller's mount effect, which runs after paint and may come after the typing.
// `bound` ({ value, onChange }) keeps the path in the caller's own state instead (an export's
// remembered folder), so typing, browsing and going up all land there.
export function useFolder(pick: BrowsePick, bound: BoundPath | null = null): Folder {
  const showBanner = useBanner();
  const [ownPath, setOwnPath] = useState("");
  const path = bound ? bound.value : ownPath;
  const setPathState = bound ? bound.onChange : setOwnPath;
  const [parent, setParent] = useState<string | null>(null);
  const [entries, setEntries] = useState<BrowseEntry[]>([]);
  const latestAsk = useRef(0);
  const touches = useRef(0);
  const hasListed = useRef(false);
  const browse = (target?: string | null): Promise<void> => {
    const ask = ++latestAsk.current;
    const touchesAtAsk = touches.current;
    return api
      .browse(target || undefined, pick)
      .then((listing) => {
        if (ask !== latestAsk.current) return;
        hasListed.current = true;
        if (touches.current === touchesAtAsk) setPathState(listing.path || "");
        setParent(listing.parent ?? null);
        setEntries(listing.entries);
      })
      .catch((error: Error) => { showBanner.error(error); });
  };
  const setPath = (text: string) => {
    latestAsk.current += 1;
    setPathState(text);
  };
  const touch = () => { touches.current += 1; };
  const start = () => {
    if (latestAsk.current === 0) void browse();
  };
  const started = () => latestAsk.current > 0;
  return { pick, path, setPath, touch, parent, entries, browse, start, started, listed: () => hasListed.current };
}

type IconComponent = (props: IconProps) => JSX.Element;

type BrowseListProps = {
  folder: Folder;
  className: string;
  onFile: ((path: string) => void) | null;
  chosen: string | null;
  fileIcon: IconComponent | null;
  badge: ((entry: BrowseEntry) => ComponentChildren) | null;
  empty: ComponentChildren;
};

// The list under the path: up one folder, then its folders and the files it may pick.
function BrowseList({ folder, className, onFile, chosen, fileIcon: FileIcon, badge, empty }: BrowseListProps): JSX.Element {
  const { parent, entries, browse } = folder;
  return (
    <ul class={"browse-list" + (className ? " " + className : "")}>
      <li class="browse-up"><button type="button" class="browse-row" title={t("up one folder")} disabled={parent == null} onClick={() => browse(parent)}>
        <IconArrowUp size="md" /> {t("up")}</button></li>
      {entries.map((entry) => {
        const isFolder = entry.kind !== "file";
        return (
          <li key={entry.path} class={!isFolder && chosen === entry.path ? "on" : ""}>
            <button type="button" class="browse-row" onClick={() => (isFolder ? browse(entry.path) : onFile && onFile(entry.path))}>
              {isFolder ? <IconFolder size="md" /> : FileIcon && <FileIcon size="md" />} {entry.name}
              {badge && badge(entry)}
            </button>
          </li>
        );
      })}
      {entries.length === 0 && folder.listed() && <li class="browse-none hint">{empty}</li>}
    </ul>
  );
}

// The files each pick takes, for the system's window: /browse's own endings (routes/browse.py; a
// test holds the two together), and what they are called in its filter.
const FILES: Partial<Record<BrowsePick, { files: string[]; kind: string }>> = {
  workflow: { files: ["json"], kind: w("workflows") },
  video: { files: ["avi", "m4v", "mkv", "mov", "mp4", "webm"], kind: w("videos") },
  program: { files: ["exe"], kind: w("programs") },
};

// Asks the system's window for what `folder` picks, opened at the path shown; a cancel changes nothing.
async function pickInWindow(folder: Folder, title: string, onFile: ((path: string) => void) | null): Promise<void> {
  const taken = FILES[folder.pick];
  const path = await pickPath({ title, start: folder.path, ...(taken && { files: taken.files, kind: tw(taken.kind) }) });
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
  chosen?: string | null;
  fileIcon?: IconComponent | null;
  badge?: ((entry: BrowseEntry) => ComponentChildren) | null;
  empty?: ComponentChildren;
  className?: string;
};

// `folder` is useFolder's. `label` names the field, `hint` says what the folder is for, `className`
// goes on the list; `name` names the path's input where the caller draws the caption (a settings
// row). The list starts shut (`open` starts it open, where choosing is the dialog's whole job) and
// is read the first time it opens. A folder row goes in; a file row calls `onFile(path)`, and the
// one `chosen` is marked. `fileIcon` draws beside a file, `badge(entry)` after its name, `empty` is
// said when there is nothing to list. In the desktop window `open` opens the system's window at once.
export function FolderField({
  folder, label = null, name = null, hint = null, open: startOpen = false, onFile = null, chosen = null,
  fileIcon = null, badge = null, empty = t("no subfolders here"), className = "",
}: FolderFieldProps): JSX.Element {
  const { path, setPath, touch, browse } = folder;
  const isSystem = inDesktopWindow();
  const [isOpen, setOpen] = useState(startOpen && !isSystem);
  const askSystem = () => pickInWindow(folder, label || name || t("choose…"), onFile);
  useEffect(() => { if (isSystem && startOpen) void askSystem(); }, []);
  const handleToggle = () => {
    if (isSystem) { void askSystem(); return; }
    if (!isOpen && !folder.listed()) browse(path || undefined);
    setOpen(!isOpen);
  };
  const goTo = (target: string) => { browse(target); if (!isSystem) setOpen(true); };

  const bar = (
    <div class="browse-bar">
      <TextField bare label={label || name || t("path")} title={t("type or paste a path, then press Enter")}
        value={path} placeholder={t("paste a path, or choose one")}
        onFocus={touch} onInput={(event) => setPath(event.currentTarget.value)} onEnter={(event) => goTo((event.currentTarget as HTMLInputElement).value)} />
      <button type="button" class="btn tonal" aria-expanded={isSystem ? undefined : isOpen} onClick={handleToggle}>
        {folder.pick === "folder" ? t("choose…") : t("choose files…")}</button>
    </div>
  );
  return (
    <div class="folder-field">
      {label ? <label class="field"><span>{label}</span>{bar}</label> : bar}
      {isOpen && <BrowseList folder={folder} className={className} onFile={onFile} chosen={chosen} fileIcon={fileIcon} badge={badge} empty={empty} />}
      {hint && <span class="hint">{hint}</span>}
    </div>
  );
}
