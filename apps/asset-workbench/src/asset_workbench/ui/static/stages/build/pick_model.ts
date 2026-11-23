// What the pick page (pick.tsx) works out: the grouping knobs and their summary, the suggested
// picks, a tile's classes, and the size line over the picks.

import { surveyOf } from "./sizes.js";
import type { Survey } from "./sizes.js";
import { t, w } from "../../lib/i18n.js";

export type PickKnobs = Schema<"PickKnobs">;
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
};

export function fmt(sharp: number): string {
  return sharp >= 1000 ? (sharp / 1000).toFixed(1) + "k" : String(Math.round(sharp));
}

export const KEYS =
  w("arrows move · space or click picks · shift-click takes a range · ctrl+a picks every frame · l or double-click enlarges · ctrl+z undoes");

// "runs: t 5 · vs last · no cuts": the folded grouping knobs, said in one line.
export function groupingSummary(knobs: PickKnobs): string {
  const cuts = knobs.scenes ? t("cuts at {n}", { n: knobs.scene_threshold }) : t("no cuts");
  return t("runs: t {threshold} · vs {compare} · {cuts}", { threshold: knobs.threshold, compare: knobs.compare, cuts });
}

export function suggestedOf(frames: PickFrame[]): Set<number> {
  return new Set(frames.filter((frame) => frame.suggested).map((frame) => frame.index));
}

export function sameSet<T>(a: ReadonlySet<T>, b: ReadonlySet<T>): boolean {
  if (a.size !== b.size) return false;
  for (const item of a) if (!b.has(item)) return false;
  return true;
}

// Runs alternate two tones along the tiles' feet, so where one ends shows without a badge.
export function cellClass(frame: PickFrame, isSelected: boolean, isFlagged: boolean, isHidden: boolean): string {
  return (
    "cell" +
    (frame.group % 2 ? " run-b" : " run-a") +
    (isSelected ? " selected" : "") +
    (frame.suggested ? " suggested" : "") +
    (isFlagged ? " flagged" : "") +
    (isHidden ? " hidden" : "")
  );
}

// A selection held from the last look at this folder, when every index is still a frame; null
// when there is none (or storage is blocked: the picking matters more).
export function heldSelection(selectionKey: string, count: number): Set<number> | null {
  try {
    const saved: unknown = JSON.parse(sessionStorage.getItem(selectionKey) || "[]");
    if (Array.isArray(saved) && saved.length && saved.length <= count
      && saved.every((i) => Number.isInteger(i) && i >= 0 && i < count)) return new Set(saved as number[]); // checked just above
  } catch (error) {
    /* storage can be blocked; the picking matters more */
  }
  return null;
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
