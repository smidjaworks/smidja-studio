// The open dialog: where a project begins, from the tabs' "+ open" menu or the landing page's
// doors. A folder browser on the left, closed projects on the right, and the footer's two ways
// in: open the folder as a project, or open it straight onto the build steps, whose start page
// imports a folder or a video. Cancel leaves the page where it was; no half-made tab is left.

import type { JSX } from "preact";
import { useEffect } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { IconFolder } from "../ui/icons.js";
import { FolderField, useFolder } from "../shared/folder_browser.js";
import { useAction } from "../ui/action.js";
import { t } from "../lib/i18n.js";

// A project closed from its tab, to bring back.
type ClosedProject = { path: string; label: string };
type Opened = (project: Answer<"openProject">, id: string) => void;

type ClosedListProps = { closed: ReadonlyArray<ClosedProject>; onReopen: (entry: ClosedProject) => void };

function ClosedList({ closed, onReopen }: ClosedListProps): JSX.Element {
  if (closed.length === 0) return <p class="hint">{t("a game closed from its tab shows here, to bring back")}</p>;
  return <ul class="browse-list">
    {closed.map((entry) => <li key={entry.path}>
      <button type="button" class="browse-row" title={entry.path} onClick={() => onReopen(entry)}>
        <IconFolder size="md" /> {entry.label}
      </button>
    </li>)}
  </ul>;
}

type OpenDialogProps = {
  intent?: string | null;
  closed?: ReadonlyArray<ClosedProject>;
  onOpened: Opened;
  onOpenedForFrames: Opened;
  onReopen: (entry: ClosedProject) => void;
  onClose: () => void;
};

// `intent` is "frames" when the footage door led here: the primary button then is the one that
// skips the make steps. `closed` is the projects closed from their tab, newest first.
export function OpenDialog({ intent, closed = [], onOpened, onOpenedForFrames, onReopen, onClose }: OpenDialogProps): JSX.Element {
  const isFootage = intent === "frames";
  const folder = useFolder("folder");
  const { path } = folder;
  const { busy, problem, run } = useAction({ inline: true });

  // The first listing never wins over a path already typed (or Enter already pressed).
  useEffect(() => { folder.start(); }, []);

  const openFolder = (then: Opened) => run(() => api.projects.openPath(path), { onDone: ([project, id]) => then(project, id) });

  return <Dialog size="medium" label={t("open a game")} locked={busy} onClose={onClose}>
    <DialogHeader title={t("open a game")} onClose={onClose} />
    <div class="dialog-body handoff open-dialog">
      <div class="handoff-main">
        <FolderField folder={folder} open
          badge={(entry) => entry.project && <span class="badge info" title={t("the workbench has worked in this folder")}>{t("game")}</span>} />
        <DialogError error={problem} />
      </div>

      <div class="handoff-side">
        <div class="handoff-field">
          <div class="card-label">{t("closed games")}</div>
          <ClosedList closed={closed} onReopen={onReopen} />
        </div>
        <p class="hint">{t("renders/ and frames/ live under the folder you open; the workbench keeps its own state, prompts included, in .asset-workbench/")}</p>
      </div>
    </div>
    <div class="dialog-footer open-foot">
      <span class="open-path" title={path}>{path || t("choose a folder")}</span>
      <button class="btn text" onClick={onClose}>{t("cancel")}</button>
      <button class={"btn " + (isFootage ? "filled" : "tonal")} disabled={!path || busy}
        title={t("skip the make steps: bring in a folder of images or a video and work on those")}
        onClick={() => openFolder(onOpenedForFrames)}>{t("open on frames or video")}</button>
      <button class={"btn " + (isFootage ? "tonal" : "filled")} disabled={!path || busy}
        onClick={() => openFolder(onOpened)}>{busy ? t("opening…") : t("open game")}</button>
    </div>
  </Dialog>;
}
