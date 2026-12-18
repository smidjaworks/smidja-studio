// The open dialog: where a project begins in a browser, from the tabs' "+ open" menu or the landing
// page's doors (the desktop window asks the system's own folder window instead, app/open_game.ts,
// and at most GodotOpenDialog, at the foot). A folder browser on the left; on the right the way in
// (open the folder as a project, or straight onto the build steps, whose start page imports a folder or a video) and the closed
// projects; one yes in the footer. Cancel leaves the page where it was; no half-made tab is left.
// A Godot project's folder gets a card of its own (canvas 2026-11-21, 1A): its name and Godot, where
// the work goes (smidja/, which Godot skips), and keeping renders and frames out of git.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { IconFolder } from "../ui/icons.js";
import { Captioned } from "../ui/fields.js";
import { ChipGroup } from "../ui/chip.js";
import { FolderField, isWorkedIn, useFolder } from "../shared/folder_browser.js";
import type { Folder } from "../shared/folder_browser.js";
import { useAction } from "../ui/action.js";
import { useAnswer } from "../lib/hooks.js";
import { Facts } from "../ui/facts.js";
import { Check, checkedOf } from "../ui/toggles.js";
import { t, tw, w } from "../lib/i18n.js";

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

type Way = "game" | "frames";
const WAYS: { id: Way; title: string; body: string }[] = [
  { id: "game", title: w("as a game"), body: w("its prompts, renders and catalog, from the make steps on") },
  { id: "frames", title: w("on frames or video"), body: w("skip the make steps: bring in a folder of images or a video and work on those") },
];

// How the folder opens: what the person chose, else a game when the workbench has worked in it
// (it holds .asset-workbench/), else what the door that led here was for.
function useWay(folder: Folder, intent: string | null | undefined) {
  const [chosen, choose] = useState<Way | null>(null);
  const isGame = isWorkedIn(folder.entries);
  const way: Way = chosen ?? (isGame ? "game" : intent === "frames" ? "frames" : "game");
  return { way, choose, isGame: isGame && !chosen };
}

type FolderGodot = Answer<"readGodotFolder">;

// The folder's project.godot, read a moment after the path changes; null for any other folder.
function useGodotFolder(path: string): FolderGodot | null {
  const where = path.trim();
  const asked = useAnswer<FolderGodot>(() => (where ? api.projects.godotFolder(where) : null), [where],
    { delay: (held) => (held ? 300 : 0), empty: null });
  return asked.answer && asked.answer.project ? asked.answer : null;
}

type GodotCardProps = { godot: FolderGodot; gitignore: boolean; onGitignore: (isOn: boolean) => void };

// What opening a Godot project does: its facts, where the work goes, and .gitignore's lines.
function GodotCard({ godot, gitignore, onGitignore }: GodotCardProps): JSX.Element {
  return <div class="card">
    <div class="card-label">{t("a Godot project")}</div>
    <Facts label={t("the Godot project")} items={[
      [t("name"), godot.name],
      [t("made with"), godot.version ? "Godot " + godot.version : null],
    ]} />
    <p class="hint">{t("The game's work goes in smidja/ inside it, which Godot skips. Sync writes the art to res://art/.")}</p>
    {godot.gitignore.length > 0 && <Check label={t("keep renders and frames out of git (.gitignore)")} checked={gitignore}
      onChange={(e) => onGitignore(checkedOf(e))} />}
  </div>;
}

type WayCardsProps = { way: Way; isGame: boolean; onWay: (way: Way) => void };

// The way in, as chips with one hint (desktop look canvas 2026-12-04, G): what the chosen way
// does, or that the folder was worked in, so as a game is chosen. One yes in the foot.
function WayCards({ way, isGame, onWay }: WayCardsProps): JSX.Element {
  const chosen = WAYS.find((one) => one.id === way) ?? WAYS[0];
  return <Captioned label={t("open it")}>
    <ChipGroup className="handoff-choices" label={t("open it")} options={WAYS.map((one) => [one.id, tw(one.title)])} value={way} onChange={(id) => onWay(id as Way)} />
    <span class="hint">{isGame ? t("the workbench has worked in this folder: as a game is chosen") : tw(chosen.body)}</span>
  </Captioned>;
}

// `intent` is "frames" when the footage door led here: the way in then starts on frames. `closed`
// is the projects closed from their tab, newest first.
export function OpenDialog({ intent, closed = [], onOpened, onOpenedForFrames, onReopen, onClose }: OpenDialogProps): JSX.Element {
  const folder = useFolder("folder");
  const { path } = folder;
  const { way, choose, isGame } = useWay(folder, intent);
  const { busy, problem, run } = useAction({ inline: true });
  const godot = useGodotFolder(path);
  const [gitignore, setGitignore] = useState(true);

  // The first listing never wins over a path already typed (or Enter already pressed).
  useEffect(() => { folder.start(); }, []);

  const then = way === "frames" ? onOpenedForFrames : onOpened;
  const openFolder = () => run(() => api.projects.openPath(path, godot ? { gitignore: gitignore && godot.gitignore.length > 0 } : undefined), { onDone: ([project, id]) => then(project, id) });

  return <Dialog size="medium" label={t("open a game")} locked={busy} onClose={onClose}>
    <DialogHeader title={t("open a game")} onClose={onClose} />
    <div class="dialog-body handoff open-dialog">
      <div class="handoff-main">
        <FolderField folder={folder} open
          badge={(entry) => entry.project && <span class="badge info" title={t("the workbench has worked in this folder")}>{t("game")}</span>} />
        <DialogError error={problem} />
      </div>

      <div class="handoff-side">
        {godot && <GodotCard godot={godot} gitignore={gitignore} onGitignore={setGitignore} />}
        <WayCards way={way} isGame={isGame} onWay={choose} />
        <div class="handoff-field">
          <div class="card-label">{t("closed games")}</div>
          <ClosedList closed={closed} onReopen={onReopen} />
        </div>
      </div>
    </div>
    <div class="dialog-footer open-foot">
      <span class="open-path" title={path}>{path || t("choose a folder")}</span>
      <button class="btn text" onClick={onClose}>{t("cancel")}</button>
      <button class="btn filled" disabled={!path || busy} aria-busy={busy} onClick={openFolder}>
        {busy ? t("opening…") : way === "frames" ? t("open on frames or video") : t("open game")}</button>
    </div>
  </Dialog>;
}

type GodotOpenProps = { path: string; godot: FolderGodot; onOpened: Opened; onClose: () => void };

// The one question a folder picked in the system's window may still need: a Godot project whose
// .gitignore does not name what the workbench writes is the person's file, so it is asked first.
export function GodotOpenDialog({ path, godot, onOpened, onClose }: GodotOpenProps): JSX.Element {
  const { busy, problem, run } = useAction({ inline: true });
  const [gitignore, setGitignore] = useState(true);
  const open = () => run(() => api.projects.openPath(path, { gitignore }), { onDone: ([project, id]) => onOpened(project, id) });
  return <Dialog size="small" label={t("open a game")} locked={busy} onClose={onClose}>
    <DialogHeader title={t("open a game")} onClose={onClose} />
    <div class="dialog-body">
      <GodotCard godot={godot} gitignore={gitignore} onGitignore={setGitignore} />
      <DialogError error={problem} />
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn text" disabled={busy} onClick={onClose}>{t("cancel")}</button>
      <button type="button" class="btn filled" disabled={busy} aria-busy={busy} onClick={open}>{busy ? t("opening…") : t("open game")}</button>
    </div>
  </Dialog>;
}
