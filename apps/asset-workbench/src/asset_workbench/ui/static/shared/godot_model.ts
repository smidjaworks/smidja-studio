// A game that lives in a Godot project (ADR 0006; canvas 2026-11-21, 2A + 2B): what the Godot tab
// and about's sync dialog say of a sync plan, and where the open Godot game's exports start. The
// server plans and syncs (features/catalog/exports/godot_sync.py); this module only words it.

import { agoText } from "../lib/format.js";
import { t, tn } from "../lib/i18n.js";

export type GodotGame = Answer<"readGodotGame">;
export type SyncPlan = Answer<"planGodotSync">;
export type SyncRow = SyncPlan["rows"][number];
export type Synced = Answer<"syncGodot">;
type RowState = SyncRow["state"];
type Studio = Answer<"getProjectState">;

// Each state's badge: its look (a `.badge` class) and its words.
export function stateBadge(state: RowState): { look: string; word: string } {
  if (state === "new") return { look: "info", word: t("new") };
  if (state === "update") return { look: "info", word: t("update") };
  if (state === "changed") return { look: "warn", word: t("changed in Godot · kept") };
  return { look: "mini", word: t("unchanged") };
}

// What a file is, as the table says it: Godot's own resource names stay as Godot writes them.
export function whatWord(what: SyncRow["what"]): string {
  if (what === "SpriteFrames" || what === "TileSet") return what;
  if (what === "sheet") return t("sheet");
  if (what === "atlas") return t("atlas");
  if (what === "level") return t("level");
  if (what === "picture") return t("picture");
  return t("manifest");
}

// The files a sync changes or keeps: every one that is not the same already.
export const changing = (plan: SyncPlan): SyncRow[] => plan.rows.filter((row) => row.state !== "unchanged");

// How many files a sync writes: the new ones and the updates (a file changed in Godot is kept).
export const writes = (plan: SyncPlan): number => plan.counts.new + plan.counts.update;

// When the game was last synced, in a few words.
export const syncedLine = (synced: string | null): string =>
  (synced ? t("last synced {when}", { when: agoText(synced) }) : t("never synced"));

// The toast after a sync, in the past tense, with what was kept as Godot has it.
export function syncedSaid(done: Synced, game: string): string {
  const wrote = tn(done.written.length, "synced {n} file to {game}", "synced {n} files to {game}", { game });
  return done.kept.length ? wrote + "; " + tn(done.kept.length, "kept {n} changed in Godot", "kept {n} changed in Godot", {}) : wrote;
}

// What about's sync row says of the plan: how much a sync would change.
export function changesLine(plan: SyncPlan | null): string {
  if (!plan) return t("reading what a sync would write…");
  const n = writes(plan);
  if (n === 0) return t("Everything in the art folder is as the workbench has it.");
  return tn(n, "{n} file changed since the last sync.", "{n} files changed since the last sync.");
}

// ---- where the open Godot game's exports start ----

type OpenGodot = { folder: string; art: string };
let openGodot: OpenGodot | null = null;

// Told each time the open game's state is read (app/projects.ts): a Godot game's project and
// art folder, or none.
export function rememberGame(studio: Studio | null): void {
  const was = openGodot;
  openGodot = studio && studio.godot && studio.art_folder ? { folder: studio.game_folder, art: studio.art_folder } : null;
  if (was?.folder !== openGodot?.folder || was?.art !== openGodot?.art) tellFollowers();
}

// The open Godot game's folders: the project (a level export's) and its art folder (the game
// export's); null for any other game.
export const godotFolders = (): OpenGodot | null => openGodot;

const inside = (path: string, folder: string): boolean => {
  const norm = (p: string) => p.replace(/\\/g, "/").replace(/\/+$/, "").toLowerCase();
  return !!path && (norm(path) === norm(folder) || norm(path).startsWith(norm(folder) + "/"));
};

// The folder an export starts on in a Godot game: `own` when it is inside the project, else
// `start` (the project or its art folder). Any other game keeps `own`.
export function startFolder(own: string, which: "folder" | "art"): string {
  if (!openGodot || inside(own, openGodot.folder)) return own;
  return openGodot[which];
}

// ---- who follows the open Godot game (the status panel's row, shared/godot_status.ts) ----

const followers = new Set<() => void>();
const tellFollowers = (): void => { followers.forEach((hear) => hear()); };

// `hear()` each time another Godot game opens, or a sync or a new art folder changes what a sync
// would write; answers the way to stop hearing.
export function followGodot(hear: () => void): () => void {
  followers.add(hear);
  return () => { followers.delete(hear); };
}

// A sync ran, or the art folder moved: what a sync would write is read again.
export const godotPlanChanged = (): void => { tellFollowers(); };
