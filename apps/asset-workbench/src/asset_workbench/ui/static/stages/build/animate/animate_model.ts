// What a sheet's animation is, as the page holds it: its timing knobs (kept with it in the
// atlas), the preview file's knobs (remembered between visits), its repeats by sheet frame and
// its runs; and the pure steps between that and what the server reads and answers (positions in
// the frames played, holds counted from 0, an animation kept in parts shown as one row). No
// component and no hook here: animate.tsx and its parts (animate_*.tsx) draw from it, and
// compose reuses DEFAULTS and payload.

import { t, tn, w } from "../../../lib/i18n.js";
import { DEFAULT_FPS } from "../../../lib/player.js";

// What an animation is: kept with it in the atlas.
export const TIMING = {
  frames: [] as number[],
  fps: DEFAULT_FPS as number | string,
  duration: "" as number | string,
  durations: "",
  holds: "",
  loop: 0 as number | string,
  reverse: false,
  boomerang: false,
};

// What only shapes a preview file of it, remembered between visits.
export const FILE = {
  format: "gif",
  scale: "" as number | string,
  resize: "",
  resample: "nearest",
  background: "none",
  colors: 256 as number | string,
  dither: true,
  lossless: true,
  quality: 80 as number | string,
};
export const FILE_KEY = "animate.file";

type Timing = typeof TIMING;
export type FileKnobs = typeof FILE;
export type AnimKnobs = Timing & FileKnobs;

// Compose times its drawn frames with the same knobs.
export const DEFAULTS: Omit<AnimKnobs, "frames"> = (({ frames, ...timing }) => ({ ...timing, ...FILE }))(TIMING);

// What the list has chosen when it is no animation of the sheet: a new one, or a flip being made.
export const NEW = "+new";
export const NEW_FLIP = "+flip";

// A sheet frame played several times where it stands: {sheet frame: times}.
export type Repeats = Record<number, number>;
// A stretch of sheet frames played `times` over, by sheet frame (`times` 0: until the game says).
export type Run = { from: number; to: number; times: number };
// The frames being picked for a run: where the pick started, and the stretch it covers.
export type Picking = { anchor: number; from: number; to: number };

// One animation of the atlas, as the server answers it.
export type SheetAnimation = {
  name: string;
  frames: number[];
  durations: number[];
  loop: number;
  knobs?: KeptKnobs;
  flip_of?: string;
  flip?: "h" | "v";
  part_of?: string;
  part?: string;
};
// A list row: an animation, or one kept in parts (a run until the game says) shown as one.
export type AnimRow = SheetAnimation & { parts?: SheetAnimation[] };
// The knobs an animation was made with, as the atlas keeps them.
type KeptKnobs = {
  frames?: number[];
  fps?: number | string;
  duration?: number | string;
  durations?: string;
  holds?: string[];
  loop?: number;
  reverse?: boolean;
  boomerang?: boolean;
  repeats?: string[];
  runs?: { start: number; end: number; times: number }[];
};
// A set on the sheet, where its frames sit.
type SheetSet = { set: string; first: number; count: number; own?: boolean };
// The saved sheet, as /animate/state.json answers it.
export type SheetState = {
  sheet: string | null;
  count: number;
  animations: SheetAnimation[];
  sets: SheetSet[];
  behind: boolean;
  revision: string;
};
// What every write to the sheet's animations answers: them, and the revision the sheet is at now.
export type Stored = Pick<SheetState, "animations" | "revision">;
// What plays, as /animate/plan answers it.
export type Seam = { from: number; to: number; difference: number; typical: number; jumps: boolean };
export type Plan = {
  order: number[];
  durations?: number[];
  effective: number[];
  passes?: ([number, number] | null)[];
  parts?: { start: number; loop: number; end: number } | null;
  seam?: Seam | null;
  size: number[];
  played: number;
  total_ms: number;
  notes: string[];
};
// What an editor opens with: a saved animation's knobs, a draft left unsaved, or a copy.
export type Draft = { knobs: Timing; repeats: Repeats; runs?: Run[]; name?: string; dirty?: boolean };

// Frames are counted from 1 on the page and from 0 by the builder (canvas 2026-10-23 audit, 4A):
// a typed hold ("5-8=200") is shifted down on its way out and up on its way back. A 0 typed
// becomes "-1", which the builder turns down, rather than quietly meaning the first frame.
const shiftHold = (text: string, by: number) =>
  text.replace(/^(\d+)(?:-(\d+))?(?==)/, (_, a: string, b?: string) =>
    [a, b].filter((n) => n != null).map((n) => Number(n) + by).join("-"));
const holdsOut = (text: string): string[] =>
  text ? text.split(",").map((part) => part.trim()).filter(Boolean).map((part) => shiftHold(part, -1)) : [];
const holdsIn = (list: string[] | null | undefined): string => (list || []).map((part) => shiftHold(part, 1)).join(", ");

const orNull = (value: number | string) => (value === "" ? null : Number(value));

// `repeats` is {position: times}, positions counted in the frames played; `runs` are
// {start, end, times} in positions too (see runsAt).
export function payload(
  knobs: Partial<Timing> & FileKnobs & Omit<Timing, "frames">,
  repeats: Record<number, number> = {},
  runs: { start: number; end: number; times: number }[] = [],
) {
  return {
    ...(knobs.frames && knobs.frames.length ? { frames: knobs.frames } : {}),
    format: knobs.format,
    fps: orNull(knobs.fps),
    duration: orNull(knobs.duration),
    durations: knobs.durations || null,
    holds: holdsOut(knobs.holds),
    repeats: Object.entries(repeats)
      .filter(([, times]) => times > 1)
      .map(([index, times]) => `${index}=${times}`),
    loop: Number(knobs.loop),
    reverse: knobs.reverse,
    boomerang: knobs.boomerang,
    scale: orNull(knobs.scale),
    resize: knobs.resize || null,
    resample: knobs.resample,
    background: knobs.background,
    colors: Number(knobs.colors),
    dither: knobs.dither,
    lossless: knobs.lossless,
    quality: Number(knobs.quality),
    ...(runs.length ? { runs } : {}),
  };
}

// The holds knob's own hold of one position (`k`, from 0; the text counts from 1, `6=280`), the
// last one typed winning as the builder's does; null when only a range or none holds it.
export function heldAt(text: string, k: number): number | null {
  let ms: number | null = null;
  for (const part of text.split(",")) {
    const match = /^\s*(\d+)\s*=\s*(\d+)\s*$/.exec(part);
    if (match && Number(match[1]) === k + 1) ms = Number(match[2]);
  }
  return ms;
}

// The holds knob with position `k` (from 0) held `ms`, or let go (null): its own holds taken out
// and the new one put last, so it wins over a range that covers it too.
export function withHold(text: string, k: number, ms: number | null): string {
  const kept = text.split(",").map((part) => part.trim()).filter((part) => part && heldAt(part, k) === null);
  return [...kept, ...(ms === null ? [] : [`${k + 1}=${ms}`])].join(", ");
}

// The frames an animation is made of: its own list, or the whole sheet.
export const baseOf = (knobs: { frames?: number[] }, count: number): number[] =>
  knobs.frames && knobs.frames.length ? knobs.frames : Array.from({ length: count }, (_, i) => i);

// The page's repeats are by sheet frame; the server counts positions in the frames played.
export function byPosition(repeats: Repeats, base: number[]): Record<number, number> {
  const out: Record<number, number> = {};
  for (const [src, times] of Object.entries(repeats)) {
    const at = base.indexOf(Number(src));
    if (at >= 0) out[at] = times;
  }
  return out;
}

// Runs are kept by sheet frame ({from, to, times}; `times` 0 plays until the game says), as
// repeats are, in the order they play; the server counts positions in the frames played.
export function runsAt(runs: Run[], base: number[]): { start: number; end: number; times: number }[] {
  const at = (src: number) => base.indexOf(src);
  return runs
    .map((r) => ({ start: Math.min(at(r.from), at(r.to)), end: Math.max(at(r.from), at(r.to)), times: r.times }))
    .filter((r) => r.start >= 0)
    .sort((a, b) => a.start - b.start);
}
export const inOrder = (runs: Run[], base: number[]): Run[] => [...runs].sort((a, b) => base.indexOf(a.from) - base.indexOf(b.from));

// The runs as typed: frames as the strip numbers them, "3-6x3"; "x0" until the game says.
export const runsText = (runs: Run[]): string =>
  runs.map((r) => `${r.from === r.to ? r.from + 1 : `${r.from + 1}-${r.to + 1}`}x${r.times}`).join(", ");
export function parseRuns(text: string, base: number[]): Run[] | null {
  const out: Run[] = [];
  for (const part of text.split(",").map((p) => p.trim()).filter(Boolean)) {
    const m = /^(\d+)(?:\s*-\s*(\d+))?\s*[x×*]\s*(\d+)$/i.exec(part);
    if (!m) return null;
    const a = Number(m[1]) - 1;
    const b = Number(m[2] ?? m[1]) - 1;
    const times = Number(m[3]);
    if (!base.includes(a) || !base.includes(b) || times > 99 || times === 1) return null;
    const [from, to] = base.indexOf(a) <= base.indexOf(b) ? [a, b] : [b, a];
    out.push({ from, to, times });
  }
  return inOrder(out, base);
}
export const runLabel = (from: number, to: number): string => (from === to ? `${from + 1}` : `${from + 1} – ${to + 1}`);

// An animation kept in parts (a run until the game says) is one row; its loop part holds the knobs.
export function grouped(animations: SheetAnimation[]): AnimRow[] {
  const rows: AnimRow[] = [];
  for (const a of animations) {
    if (!a.part_of) { rows.push(a); continue; }
    let row = rows.find((r) => r.parts && r.name === a.part_of);
    if (!row) { row = { name: a.part_of, parts: [], frames: [], durations: [], loop: 0 }; rows.push(row); }
    row.parts!.push(a);
    row.frames = [...row.frames, ...a.frames];
    row.durations = [...row.durations, ...a.durations];
    if (a.knobs) row.knobs = a.knobs;
  }
  return rows;
}

// A list row's line under its name.
export function rowSummary(a: AnimRow): string {
  if (a.flip_of) return t("flip of {name} · {way}", { name: a.flip_of, way: a.flip === "v" ? t("up – down") : t("left – right") });
  const unique = [...new Set(a.frames)];
  if (a.parts) return `${tn(unique.length, "{n} frame", "{n} frames")} · ${a.parts.map((p) => p.part).join(", ")}`;
  const ms = a.durations.reduce((t, d) => t + d, 0);
  return `${tn(unique.length, "{n} frame", "{n} frames")} · ${ms} ms · ${a.loop ? `${a.loop}×` : t("loops")}`;
}

// The frames a new animation starts on: the whole sheet, or, when other sets joined it, the open
// set's own (the sets' frames may not be the same size, and then do not play as one).
function startFrames(sets: SheetSet[] | undefined): number[] {
  if (!sets || sets.length < 2) return [];
  const own = sets.find((s) => s.own) || sets[0];
  return Array.from({ length: own.count }, (_, i) => own.first + i);
}

// The animation's frames are all of the sheet's, in its order: it keeps no list of its own.
export const isWhole = (frames: number[], count: number): boolean => frames.length === count && frames.every((f, i) => f === i);

// The strip's tiles, left to right: the sheet's frames, with the animation's own in the order it
// plays them in the places they take (sheet canvas, O1). A frame left out keeps its place; when
// the animation plays one frame twice in its list (stored by another tool) the sheet's order shows.
export function stripOrder(base: number[], count: number): number[] {
  const inside = new Set(base);
  if (inside.size !== base.length) return Array.from({ length: count }, (_, i) => i);
  let k = 0;
  return Array.from({ length: count }, (_, src) => (inside.has(src) ? base[k++] : src));
}

// An animation as the atlas keeps it, opened again as the knobs it was made with; a new one
// (`item` null) on the sheet's `sets`.
export function opened(item: SheetAnimation | null, count: number, sets: SheetSet[] = []): Draft & { runs: Run[] } {
  const kept: KeptKnobs = (item && item.knobs) || {};
  const knobs: Timing = {
    ...TIMING,
    frames: kept.frames || (item ? item.frames.filter((f, i, all) => all.indexOf(f) === i) : startFrames(sets)),
    fps: kept.fps ?? (item ? "" : TIMING.fps),
    duration: kept.duration ?? "",
    durations: kept.durations ?? "",
    holds: holdsIn(kept.holds),
    loop: kept.loop ?? (item ? item.loop : 0),
    reverse: !!kept.reverse,
    boomerang: !!kept.boomerang,
  };
  // Stored without the knobs that made it (by another tool): play it as it is, frame by frame.
  if (item && !item.knobs) {
    knobs.frames = item.frames;
    knobs.durations = item.durations.join(",");
  }
  const base = baseOf(knobs, count);
  const repeats: Repeats = {};
  for (const text of kept.repeats || []) {
    const [at, times] = String(text).split("=").map(Number);
    if (base[at] !== undefined) repeats[base[at]] = times;
  }
  const runs = (kept.runs || [])
    .filter((r) => base[r.start] !== undefined && base[r.end] !== undefined)
    .map((r) => ({ from: base[r.start], to: base[r.end], times: r.times }));
  return { knobs, repeats, runs };
}

// The preview file's knobs out of all of them.
export const pickFile = (knobs: FileKnobs): FileKnobs =>
  Object.fromEntries(Object.keys(FILE).map((k) => [k, knobs[k as keyof FileKnobs]])) as FileKnobs;

// Whether another animation of the sheet than `own` (the one being edited) has the name typed.
export const isNameTaken = (names: string[], name: string, own: { name: string } | null): boolean =>
  !!name && name !== own?.name && names.includes(name);

// The two ways a flip mirrors.
export const FLIPS: [string, string][] = [["h", w("left – right")], ["v", w("up – down")]];

// A name for a flip of `of` that no animation has: run -> run_left, then run_left_2.
export function flipName(of: string, names: string[], flip = "h"): string {
  const stem = `${of}_${flip === "h" ? "left" : "up"}`;
  let name = stem;
  for (let n = 2; names.includes(name); n++) name = `${stem}_${n}`;
  return name;
}
