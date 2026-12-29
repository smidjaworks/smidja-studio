// The sounds and the recorded lines of a game export, in the page's words: whether they have a tab,
// the groups they stand in (a character, nobody, a dialog: a folder of the game's each), and what a row
// says of its files, when it plays and its state. The server plans them (features/catalog/exports/sounds.py).

import { hasSide, soundHref, soundSides } from "../../lib/sound_sides.js";
import { joined } from "../../lib/format.js";
import { t, tc, tn } from "../../lib/i18n.js";
import { noteOf, stateOf } from "../game_words.js";
import type { Plan, SoundRow, SoundsPlan } from "./options.js";

export const isLine = (row: Pick<SoundRow, "shelf">): boolean => row.shelf === "lines" || row.shelf === "dialogs";

// ---- whether they are there ----------------------------------------------------------------

const hasLines = (sounds: SoundsPlan | null): boolean => hasSide("voices") || !!sounds && (sounds.to_pick.lines > 0 || sounds.rows.some(isLine));
const hasAny = (sounds: SoundsPlan | null): boolean => !!sounds && sounds.rows.length + sounds.to_pick.sounds + sounds.to_pick.lines > 0;

export type SoundTab = { isOffered: boolean; isShown: boolean; hasLines: boolean };

// The choice is offered while there is a side of the sound place, the game has something of it, or
// somebody said no; the tab is there while they go. A switched off place hides the place, not what the
// game has.
export function soundTabOf(plan: Plan | null, isOn: boolean | undefined): SoundTab {
  const sounds = plan?.sounds ?? null;
  const isThere = soundSides().length > 0 || hasAny(sounds);
  return { isOffered: isThere || !isOn, isShown: !!isOn && isThere, hasLines: hasLines(sounds) };
}

// Where a take is picked: the side of what waits, the effects first; null with no place to go to.
export function pickHref({ to_pick }: SoundsPlan): string | null {
  if (to_pick.sounds > 0 && hasSide("effects")) return soundHref("effects");
  return to_pick.lines > 0 && hasSide("voices") ? soundHref("voices") : null;
}

// ---- the groups ----------------------------------------------------------------------------

export type SoundGroup = { folder: string; name: string; rows: SoundRow[] };

const folderOf = (row: SoundRow): string => row.id.slice(0, row.id.lastIndexOf("/") + 1);

function groupName(row: SoundRow): string {
  if (row.shelf === "game") return t("outside a character");
  if (row.shelf === "dialogs") return row.dialog ?? "";
  return row.shelf === "lines" ? t("{name}, outside dialogs", { name: row.owner }) : row.owner;
}

// The rows by the folder they go to, in the plan's order.
export function soundGroups(rows: ReadonlyArray<SoundRow>): SoundGroup[] {
  const groups = new Map<string, SoundGroup>();
  for (const row of rows) {
    const folder = folderOf(row);
    const group = groups.get(folder) ?? { folder, name: groupName(row), rows: [] };
    group.rows.push(row);
    groups.set(folder, group);
  }
  return [...groups.values()];
}

// "3", "2 of 3", "6 lines", "4 of 6 lines": how many of a group go.
export function groupCount(rows: ReadonlyArray<SoundRow>, going: number): string {
  const count = rows.length;
  if (rows.some(isLine)) {
    if (going < count) return t("{n} of {count} lines", { n: going, count });
    return count === 1 ? tc("voices", "{n} line", { n: count }) : tc("voices", "{n} lines", { n: count });
  }
  return going < count ? t("{n} of {count}", { n: going, count }) : String(count);
}

// ---- a row ---------------------------------------------------------------------------------

// A line is its words, as its file is named by an id.
export const soundName = (row: SoundRow): string => (isLine(row) ? row.words ?? row.name : row.name);
const fileName = (path: string): string => path.slice(path.lastIndexOf("/") + 1);

// "jump.tres · 2 takes": the file the game loads, or the first take where the engine has none.
export function filesText({ file, takes }: SoundRow): string {
  const main = file ?? takes[0]?.path;
  return main && takes.length > 0 ? joined(fileName(main), (!!file || takes.length > 1) && tn(takes.length, "{n} take", "{n} takes")) : "";
}

// When the game plays it. A dialog's line is played by its script, which needs no word.
export function playsText(row: SoundRow): string {
  if (row.shelf === "dialogs") return "";
  const when = row.shelf !== "actions" ? tc("sound", "by name") : row.frame ? t("from frame {n}", { n: row.frame + 1 }) : t("as it starts");
  return row.loop ? t("{when}, loops", { when }) : when;
}

const CHANGED: Record<string, () => string> = {
  words: () => t("its words changed"), voice: () => t("its voice changed"), direction: () => t("how it is said changed"),
};

// What a ready row has to say of itself first.
function warned({ warnings: [first], said }: SoundRow): string | null {
  if (first === "frame_past_end") return t("past the end");
  if (first === "stale") return t("older words");
  return first === "takes_gone" ? tn(Number(said.params.gone), "{n} take is gone", "{n} takes are gone") : null;
}

export type SoundState = { word: string; tone: "ok" | "warn" | "danger"; note: string };

// A row's badge, and its whole reason for the title.
export function soundState(row: SoundRow): SoundState {
  const note = noteOf(row);
  const { state, params } = row.said;
  if (state === "sound_gone") return { word: stateOf(row), tone: "danger", note };
  if (state === "ready") return { word: warned(row) ?? stateOf(row), tone: row.tone, note };
  const changed = state === "stale" ? CHANGED[String(params.changed)] : undefined;
  return { word: changed ? changed() : stateOf(row), tone: row.tone, note };
}
