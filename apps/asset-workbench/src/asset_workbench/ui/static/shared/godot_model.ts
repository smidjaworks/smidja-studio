// A game that lives in a Godot project (ADR 0006; canvas 2026-11-21, 2A + 2B): what the Godot tab
// and about's sync dialog say of a sync plan, and where the open Godot game's exports start. The
// server plans and syncs (features/catalog/exports/godot_sync.py); this module only words it.

import { agoText, joined } from "../lib/format.js";
import { t, tc, tn } from "../lib/i18n.js";
import { isInFolder } from "../lib/system.js";

export type GodotGame = Answer<"readGodotGame">;
export type SyncPlan = Answer<"planGodotSync">;
export type SyncRow = SyncPlan["rows"][number];
type Synced = Answer<"syncGodot">;
type RowState = SyncRow["state"];
// What made a file, as a search hit; opened as the palette opens one.
type Hit = Schema<"SearchHit">;
export type OpenHit = (hit: Hit) => void;
export type Badge = { look: string; word: string };
type Studio = Answer<"getProjectState">;

// Each state's badge: its look (a `.badge` class) and its words.
export function stateBadge(state: RowState): Badge {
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
  if (what === "sound") return tc("export", "sound");
  if (what === "line") return tc("export", "line");
  if (what === "take") return tc("export", "take");
  return t("manifest");
}

// The files of one thing in the game: `hit` is what made them, null for a manifest and for what
// is no longer in the game.
export type SyncSource = { key: string; hit: Hit | null; rows: SyncRow[] };

// What is heard, a take by the folder it is in: an action's sheet and its sound have the same hit, as
// a character may have a line and a sound of one name.
type Heard = "sound" | "line";
function heardOf({ what, path }: SyncRow): Heard | null {
  if (what === "sound" || what === "line") return what;
  if (what !== "take") return null;
  return /\/voices\/(lines|dialogs)\//.test(path) ? "line" : "sound";
}

export const isHeard = (row: SyncRow): boolean => heardOf(row) !== null;

const SOUND_LIST = "manifest:sounds";
function sourceKey(row: SyncRow): string {
  const { made_by: hit, what, path } = row;
  if (hit) return [hit.kind, hit.id, hit.label, heardOf(row) ?? "seen"].join(":");
  if (what !== "manifest") return "gone";
  return path.split("/").pop() === "sounds.json" ? SOUND_LIST : "manifest";
}

// The rows by what made them, in the order each first appears.
export function sourcesOf(rows: ReadonlyArray<SyncRow>): SyncSource[] {
  const sources = new Map<string, SyncSource>();
  for (const row of rows) {
    const key = sourceKey(row);
    const source = sources.get(key) ?? { key, hit: row.made_by, rows: [] };
    source.rows.push(row);
    sources.set(key, source);
  }
  return [...sources.values()];
}

export function sourceName({ hit, key }: SyncSource): string {
  if (hit) return hit.label;
  if (key === SOUND_LIST) return t("every sound");
  return key === "manifest" ? t("every sheet") : t("no longer in the game");
}

// What a source's files are, by the one that says it best (a sheet, not its atlas).
const BEST: ReadonlyArray<SyncRow["what"]> = ["level", "sheet", "TileSet", "picture", "SpriteFrames", "atlas", "manifest"];
export const whatOf = (rows: ReadonlyArray<SyncRow>): SyncRow["what"] =>
  BEST.find((what) => rows.some((row) => row.what === what)) ?? rows[0].what;

// A sound's or a line's path without what tells its files apart: its ending, a take's number.
const heardStem = ({ what, path }: SyncRow): string => path.replace(what === "take" ? /_\d+\.[^./]+$/ : /\.[^./]+$/, "");
const stemsOf = (rows: ReadonlyArray<SyncRow>): string[] => [...new Set(rows.map(heardStem))];

// What a source is, in a word: a character's lines in one dialog are several.
export function sourceWord({ hit, rows }: SyncSource): string {
  const heard = hit && heardOf(rows[0]);
  if (!heard) return whatWord(whatOf(rows));
  return heard === "line" && stemsOf(rows).length > 1 ? tc("export", "lines") : whatWord(heard);
}

const takesText = (rows: ReadonlyArray<SyncRow>): string | 0 => {
  const count = rows.filter((row) => row.what === "take").length;
  return count && tn(count, "{n} take", "{n} takes");
};

// `res://art/sounds/game/door_knock.tres · 2 takes`; of several lines the folder and how many.
function heardFiles(rows: ReadonlyArray<SyncRow>): string {
  const stems = stemsOf(rows);
  const [first] = stems;
  if (stems.length === 1) return joined(rows.find((row) => row.what !== "take")?.path ?? first, takesText(rows));
  const folder = first.slice(0, first.lastIndexOf("/") + 1);
  return joined(folder, heardOf(rows[0]) === "line" && tc("voices", "{n} lines", { n: stems.length }), takesText(rows));
}

// A source's state: its files' own when they agree, else the one to look at first and how many.
export function stateOf(rows: ReadonlyArray<SyncRow>): Badge {
  const first = (["changed", "new", "update", "unchanged"] as const).find((state) => rows.some((row) => row.state === state)) ?? "unchanged";
  const badge = stateBadge(first);
  const n = rows.filter((row) => row.state === first).length;
  return n === rows.length ? badge : { ...badge, word: `${n} · ${badge.word}` };
}

// A source's files on one line: those that differ only in their ending together
// (`res://art/fox/walk .json .png .tres`).
export function filesLine(rows: ReadonlyArray<SyncRow>): string {
  if (rows.every(heardOf)) return heardFiles(rows);
  const endings = new Map<string, string[]>();
  for (const { path } of rows) {
    const dot = path.lastIndexOf(".");
    const stem = path.slice(0, dot);
    endings.set(stem, [...(endings.get(stem) ?? []), path.slice(dot)]);
  }
  return [...endings].map(([stem, all]) => (all.length === 1 ? stem + all[0] : `${stem} ${all.join(" ")}`)).join(" · ");
}

// The files a sync changes or keeps: every one that is not the same already.
export const changing = (plan: SyncPlan): SyncRow[] => plan.rows.filter((row) => row.state !== "unchanged");

// How many files a sync writes: the new ones and the updates (a file changed in Godot is kept).
export const writes = (plan: SyncPlan): number => plan.counts.new + plan.counts.update;

// How many of the game's sheets, sounds and pictures a sync leaves out; "" when all of them go.
export const leftOut = (plan: SyncPlan): string =>
  (plan.held.length ? tn(plan.held.length, "{n} not going", "{n} not going") : "");

// When the game was last synced, in a few words.
export const syncedLine = (synced: string | null): string =>
  (synced ? t("last synced {when}", { when: agoText(synced) }) : t("never synced"));

// The toast after a sync, in the past tense, with what was kept as Godot has it and what was left out.
export function syncedSaid(done: Synced, game: string): string {
  const wrote = tn(done.written.length, "synced {n} file to {game}", "synced {n} files to {game}", { game });
  const kept = done.kept.length ? tn(done.kept.length, "kept {n} changed in Godot", "kept {n} changed in Godot", {}) : "";
  return [wrote, kept, leftOut(done)].filter(Boolean).join("; ");
}

// What about's sync row says of the plan: how much a sync would change.
export function changesLine(plan: SyncPlan | null): string {
  if (!plan) return t("reading what a sync would write…");
  const n = writes(plan);
  const out = leftOut(plan);
  if (n === 0 && !out) return t("Everything in the art folder is as the workbench has it.");
  const changed = n === 0 ? t("Nothing to write.") : tn(n, "{n} file changed since the last sync.", "{n} files changed since the last sync.");
  return out ? `${changed} ${out}.` : changed;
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

// The folder an export starts on in a Godot game: `own` when it is inside the project, else
// `start` (the project or its art folder). Any other game keeps `own`.
export function startFolder(own: string, which: "folder" | "art"): string {
  if (!openGodot || isInFolder(own, openGodot.folder)) return own;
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
