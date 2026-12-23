// What the pick page (pick.tsx) works out: the grouping knobs and their summary, the suggested
// picks, a tile's classes, and the size line over the picks.

import { surveyOf } from "./sizes.js";
import type { Survey } from "./sizes.js";
import { t, w, tc } from "../../lib/i18n.js";
import { readStored } from "../../lib/stored.js";

// The knobs as the page keeps them: `within` belongs to the open set, so it is held apart
// (pick_knobs.ts) and never remembered with these.
export type PickKnobs = Required<Omit<Schema<"PickKnobs">, "within">>;
export type PickAnswer = Schema<"PickFrames">;
export type Stretch = NonNullable<PickAnswer["stretch"]>;
export type PickFrame = Schema<"PickFrames">["frames"][number];
// The catalog height of the character a set belongs to.
export type Standing = { name: string; height: number };

export const EMPTY_KNOBS: PickKnobs = {
  unique: true,
  threshold: 5,
  compare: "last",
  scenes: false,
  scene_threshold: 0.25,
  pick: "first",
  skip_blur: true,
  by: "count",
  count: 8,
  loop: true,
};

// The most frames asked for by number: more is not an animation, and the choosing slows.
export const MOST_PICKS = 60;

// The movements a set number starts from: how many frames a game usually gives each, whether it
// repeats, and the words in a set's name that say it.
export const MOVEMENTS = [
  { id: "idle", name: w("idle"), count: 6, loop: true, said: ["idle", "stand", "standing", "breathe", "breathing"] },
  { id: "walk", name: w("walk"), count: 8, loop: true, said: ["walk", "walks", "walking"] },
  { id: "run", name: w("run"), count: 8, loop: true, said: ["run", "runs", "running", "sprint"] },
  { id: "attack", name: w("attack"), count: 6, loop: false, said: ["attack", "attacks", "slash", "swing", "punch", "kick", "cast"] },
  { id: "jump", name: w("jump"), count: 5, loop: false, said: ["jump", "jumps", "jumping", "hop", "leap"] },
  { id: "hurt", name: w("hurt"), count: 3, loop: false, said: ["hurt", "damage"] },
  { id: "death", name: w("death"), count: 6, loop: false, said: ["death", "die", "dies", "dying", "collapse"] },
] as const;
export type MovementId = (typeof MOVEMENTS)[number]["id"];
type Counts = Record<MovementId, { count: number; loop: boolean }>;

// Every movement on its usual number.
export const startingCounts = (): Counts =>
  Object.fromEntries(MOVEMENTS.map(({ id, count, loop }) => [id, { count, loop }])) as Counts; // one entry each

// The movement a set's name says ("cat-walk"), the last one when it says two ("run-attack"), or null.
export function movementIn(setName: string): MovementId | null {
  const said = setName.toLowerCase().split(/[^a-z]+/)
    .map((word) => MOVEMENTS.find((movement) => (movement.said as readonly string[]).includes(word))); // the words as plain text
  return said.filter((movement) => movement).at(-1)?.id ?? null;
}

// The frames every filter that is on (not null) lets through, or null when none is.
export function shownBy(filters: (number[] | null)[]): number[] | null {
  const on = filters.filter((filter) => filter !== null);
  return on.length ? on.reduce((a, b) => a.filter((i) => b.includes(i))) : null;
}

// The frames of the stretch picked from, beside any picked by hand outside it; null for the whole clip.
export function framesIn(stretch: Stretch | null, count: number, selected: Set<number>): number[] | null {
  if (!stretch || (stretch.first === 0 && stretch.last === count - 1)) return null;
  return Array.from({ length: count }, (_, i) => i).filter((i) => (i >= stretch.first && i <= stretch.last) || selected.has(i));
}

export function fmt(sharp: number): string {
  return sharp >= 1000 ? (sharp / 1000).toFixed(1) + "k" : String(Math.round(sharp));
}

// Which frame of a run a grouping knob names: the one kept, or the one the others are measured against.
const FRAME_WORDS: Record<string, () => string> = {
  first: () => tc("frame", "first"), middle: () => tc("frame", "middle"), last: () => tc("frame", "last"),
  sharpest: () => t("sharpest"), all: () => t("all"),
};
export const frameWord = (id: string): string => FRAME_WORDS[id]?.() ?? id;

// "runs: t 5 · vs last · no cuts": the folded grouping knobs, said in one line.
export function groupingSummary(knobs: PickKnobs): string {
  const cuts = knobs.scenes ? t("cuts at {n}", { n: knobs.scene_threshold }) : t("no cuts");
  return t("runs: t {threshold} · vs {compare} · {cuts}", { threshold: knobs.threshold, compare: frameWord(knobs.compare), cuts });
}

export function suggestedOf(frames: PickFrame[]): Set<number> {
  return new Set(frames.filter((frame) => frame.suggested).map((frame) => frame.index));
}

export function sameSet<T>(a: ReadonlySet<T>, b: ReadonlySet<T>): boolean {
  if (a.size !== b.size) return false;
  for (const item of a) if (!b.has(item)) return false;
  return true;
}

// Runs alternate two tones along the tiles' feet, so where one ends shows without a badge; picking by
// number has no runs to show.
export function cellClass(frame: PickFrame, isSelected: boolean, isFlagged: boolean, isHidden: boolean, isByRun: boolean): string {
  return (
    "cell" +
    (isByRun ? (frame.group % 2 ? " run-b" : " run-a") : "") +
    (isSelected ? " selected" : "") +
    (frame.suggested ? " suggested" : "") +
    (isFlagged ? " flagged" : "") +
    (isHidden ? " hidden" : "")
  );
}

// A selection held from the last look at this folder, when every index is still a frame; null
// when there is none (or storage is blocked: the picking matters more).
export function heldSelection(selectionKey: string, count: number): Set<number> | null {
  const saved = readStored(() => sessionStorage, selectionKey);
  const isHeld = Array.isArray(saved) && saved.length > 0 && saved.length <= count && saved.every((i) => Number.isInteger(i) && i >= 0 && i < count);
  return isHeld ? new Set(saved as number[]) : null; // checked just above
}

// The size line: it compares the picks with each other when there are any (those are the frames
// that become the animation); with none picked it looks at the whole folder.
export type SizeLine = {
  heights: number[]; scope: number[]; survey: Survey | null; offIndices: number[];
  driftOf: (i: number) => Survey["frames"][number] | null;
};

export function sizeLineOf(sizes: Schema<"PickSizes"> | null, selected: Set<number>, count: number, standing: Standing | null): SizeLine {
  const heights = sizes ? sizes.frames.map((frame) => frame.height) : [];
  const scope = (selected.size ? [...selected] : Array.from({ length: count }, (_, i) => i)).sort((a, b) => a - b);
  const survey = sizes && scope.length ? surveyOf(scope.map((i) => heights[i]), sizes.flag, standing && standing.height) : null;
  const offIndices = survey ? survey.off.map((k) => scope[k]) : [];
  const driftOf = (i: number) => (survey ? survey.frames[scope.indexOf(i)] : null);
  return { heights, scope, survey, offIndices, driftOf };
}
