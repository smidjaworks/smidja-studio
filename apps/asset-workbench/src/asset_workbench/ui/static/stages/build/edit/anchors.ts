// Anchors on the edit page: a pivot, a hurtbox, a hitbox and named points per frame, in the
// frame's own pixels (sprite_workbench/anchors.py keeps them beside the cutouts). This module is
// the held state and its arithmetic -- pure functions over `{points: [name], frames: {index: entry}}`
// that return a new value. A box's outline is anchor_shapes.ts's; the overlay that draws a frame's
// marks is anchor_layer.tsx; the pointer work that places them is placing.ts's.

import { clamp } from "../../../lib/format.js";
import { t, tn, tw, w } from "../../../lib/i18n.js";
import { boundsOf } from "./anchor_shapes.js";

export {
  MAX_CORNERS, boundsOf, convexOf, isConvex, polygonFrom, selfIntersects, shapeOf, withShape,
} from "./anchor_shapes.js";
export type { Polygon } from "./anchor_shapes.js";

// A box is a rectangle, `[x, y, w, h]`, or a shape an engine has a collider for:
// `{shape: "ellipse" | "capsule", box}` or `{shape: "polygon", points: [[x, y], ...]}`, an outline as
// drawn: concave is fine, crossing itself is not.
export type MarkBox = Schema<"AnchorBox">;
// One frame's marks: pivot, hurtbox, hitbox and points.
export type MarkEntry = Schema<"FrameAnchors">;
export type Marks = { points: string[]; frames: Record<number, MarkEntry> };
export type MarkKind = "pivot" | "hurtbox" | "hitbox" | "point";
export type BoxKind = "hurtbox" | "hitbox";
export const isBoxKind = (kind: MarkKind): kind is BoxKind => kind === "hurtbox" || kind === "hitbox";
// What a clear takes: one kind of mark, or all of them.
export type ClearScope = "all" | "pivot" | "hurtbox" | "hitbox" | "points";
// A mark's value, or one worked out per frame (null leaves that frame alone).
export type MarkValue = MarkBox | ((index: number) => MarkBox | null);

// Their words are marked for the catalog here and drawn in the page's language where they show.
export const PLACES: [MarkKind, string][] = [
  ["pivot", w("pivot")],
  ["hurtbox", w("hurtbox")],
  ["hitbox", w("hitbox")],
  ["point", w("point")],
];
// The shapes a box has by its bounds alone.
export const BOX_SHAPES: [string, string][] = [
  ["rect", w("rect")],
  ["ellipse", w("ellipse")],
  ["capsule", w("capsule")],
];
export const SHAPES: [string, string][] = [
  ...BOX_SHAPES,
  ["polygon", w("polygon")],
  ["freehand", w("freehand")],
];

/** A list's choices with their words in the page's language. */
export const inWords = <T extends string>(list: [T, string][]): [T, string][] => list.map(([id, label]) => [id, tw(label)]);

// A frame the size survey found a character in: its box and its foot are numbers then.
export type Measured = Schema<"SizeFrame"> & { top: number; left: number; foot: number };
// The survey gives every frame with a height its box (size.py), so a height says the rest is there.
export const isMeasured = (f: Schema<"SizeFrame"> | null | undefined): f is Measured => !!f && !!f.height;

// Where the feet are in a surveyed frame: the middle of the character box, on its bottom row.
export const footPivot = (f: Measured): number[] => [Math.round(f.left + f.width / 2), f.foot + 1];

export const empty = (): Marks => ({ points: [], frames: {} });

const takes = (scope: ClearScope, kind: ClearScope): boolean => scope === "all" || scope === kind;

// How many marks a clear would take, for the clear menu's counts.
export function countOf(held: Marks, scope: ClearScope, index: number | null = null): number {
  const frames = index === null ? Object.values(held.frames) : [held.frames[index]].filter(Boolean);
  let n = 0;
  for (const entry of frames) {
    if (takes(scope, "pivot")) n += entry.pivot ? 1 : 0;
    if (takes(scope, "hurtbox")) n += entry.hurtbox ? 1 : 0;
    if (takes(scope, "hitbox")) n += entry.hitbox ? 1 : 0;
    if (takes(scope, "points")) n += Object.keys(entry.points || {}).length;
  }
  return n;
}

// Take one kind of mark (or every mark) off every frame, or off `indices` only.
export function clearKind(held: Marks, scope: ClearScope, indices: number[] = Object.keys(held.frames).map(Number)): Marks {
  return touch(held, indices, (entry) => {
    if (takes(scope, "pivot")) delete entry.pivot;
    if (takes(scope, "hurtbox")) delete entry.hurtbox;
    if (takes(scope, "hitbox")) delete entry.hitbox;
    if (takes(scope, "points")) delete entry.points;
  });
}

// The server's document (frames keyed by file stem) as the page holds it (keyed by frame index).
export function fromServer(doc: Schema<"Anchors"> | null | undefined, frames: ReadonlyArray<{ index: number; name: string }>): Marks {
  const held = empty();
  if (!doc) return held;
  held.points = [...(doc.points || [])];
  const stems = new Map(frames.map((f) => [f.name.replace(/\.[^.]+$/, ""), f.index]));
  for (const [stem, entry] of Object.entries(doc.frames || {})) {
    const index = stems.get(stem);
    if (index !== undefined) held.frames[index] = JSON.parse(JSON.stringify(entry));
  }
  return held;
}

export const isEmpty = (held: Marks): boolean => Object.keys(held.frames).length === 0;

// What a save sends: the held marks, and -- when `follow` is on -- a pivot on the feet of every
// measured frame that has none, so the set's pivots stay on its foot line.
export function toServer(held: Marks, survey: Schema<"SizeSurvey"> | null, follow: boolean): { points: string[]; frames: Record<string, MarkEntry> } {
  const frames: Record<string, MarkEntry> = {};
  for (const [index, entry] of Object.entries(held.frames)) frames[index] = entry;
  if (follow && survey && !isEmpty(held)) {
    survey.frames.forEach((f, index) => {
      if (!isMeasured(f)) return;
      const entry = frames[index] || {};
      if (!entry.pivot) frames[index] = { ...entry, pivot: footPivot(f) };
    });
  }
  return { points: held.points, frames };
}

export const entryOf = (held: Marks, index: number): MarkEntry => held.frames[index] || {};

function touch(held: Marks, indices: number[], change: (entry: MarkEntry, index: number) => void): Marks {
  const frames = { ...held.frames };
  for (const index of indices) {
    const entry = { ...(frames[index] || {}) };
    change(entry, index);
    if (entry.points && !Object.keys(entry.points).length) delete entry.points;
    if (Object.keys(entry).length) frames[index] = entry;
    else delete frames[index];
  }
  return { ...held, frames };
}

// A pivot's or a box's value on the entry. A pivot is always placed as [x, y].
function setOn(entry: MarkEntry, kind: Exclude<MarkKind, "point">, value: MarkBox): void {
  if (kind === "pivot") entry.pivot = value as number[]; // a pivot is always placed as a pair
  else entry[kind] = value;
}

// Put a mark on `indices`. `value` is [x, y] for a pivot or a point, [x, y, w, h] for a box;
// a function is called per frame, for a value that depends on the frame.
export function place(held: Marks, indices: number[], kind: MarkKind, value: MarkValue, name = ""): Marks {
  const next = touch(held, indices, (entry, index) => {
    const v = typeof value === "function" ? value(index) : value;
    if (v == null) return;
    if (kind === "point") entry.points = { ...(entry.points || {}), [name]: v as number[] }; // a point is a pair
    else setOn(entry, kind, v);
  });
  if (kind === "point" && name && !next.points.includes(name)) next.points = [...next.points, name];
  return next;
}

// The entry's points but `name`, on an object of its own.
function withoutPoint(entry: MarkEntry, name: string): void {
  if (!entry.points) return;
  entry.points = { ...entry.points };
  delete entry.points[name];
}

export function clear(held: Marks, indices: number[], kind: MarkKind, name = ""): Marks {
  return touch(held, indices, (entry) => {
    if (kind === "point") withoutPoint(entry, name);
    else delete entry[kind];
  });
}

export function addPoint(held: Marks, name: string): Marks {
  return held.points.includes(name) ? held : { ...held, points: [...held.points, name] };
}

// A point name goes from the set, and from every frame that placed it.
export function removePoint(held: Marks, name: string): Marks {
  const next = touch(held, Object.keys(held.frames).map(Number), (entry) => withoutPoint(entry, name));
  return { ...next, points: held.points.filter((p) => p !== name) };
}

// Every mark of frame `from` on frame `to`.
export function copyFrom(held: Marks, from: number, to: number): Marks {
  const source = held.frames[from];
  if (!source) return held;
  return touch(held, [to], (entry) => {
    Object.assign(entry, JSON.parse(JSON.stringify(source)));
  });
}

// A box moved by (dx, dy), kept inside the frame.
function movedBox(at: MarkBox, dx: number, dy: number, size: { width: number; height: number }): MarkBox {
  const b = boundsOf(at);
  const mx = clamp(dx, -b[0], size.width - b[2] - b[0]);
  const my = clamp(dy, -b[1], size.height - b[3] - b[1]);
  if (Array.isArray(at)) return [at[0] + mx, at[1] + my, ...at.slice(2)];
  if ("points" in at) return { ...at, points: at.points.map((q) => [q[0] + mx, q[1] + my]) };
  return { ...at, box: [at.box[0] + mx, at.box[1] + my, at.box[2], at.box[3]] };
}

export function move(held: Marks, indices: number[], kind: MarkKind, name: string, dx: number, dy: number, size: { width: number; height: number }): Marks {
  return touch(held, indices, (entry) => {
    if (kind === "point" || kind === "pivot") {
      const at = kind === "point" ? (entry.points || {})[name] : entry.pivot;
      if (!at) return;
      const next = [...at];
      next[0] = clamp(at[0] + dx, 0, size.width);
      next[1] = clamp(at[1] + dy, 0, size.height);
      if (kind === "point") entry.points = { ...entry.points, [name]: next };
      else entry.pivot = next;
      return;
    }
    const at = entry[kind];
    if (at) entry[kind] = movedBox(at, dx, dy, size);
  });
}

// A corner dragged to another: the box between them, kept inside the frame and at least 1×1.
export function boxBetween(a: { x: number; y: number }, b: { x: number; y: number }, size: { width: number; height: number }): number[] {
  const x0 = Math.max(0, Math.min(a.x, b.x));
  const y0 = Math.max(0, Math.min(a.y, b.y));
  const x1 = Math.min(size.width, Math.max(a.x, b.x));
  const y1 = Math.min(size.height, Math.max(a.y, b.y));
  return [x0, y0, Math.max(1, x1 - x0), Math.max(1, y1 - y0)];
}

// How many frames carry anything, for the fold's summary and the filmstrip.
export function marked(held: Marks): number {
  return Object.keys(held.frames).length;
}

export function summary(held: Marks, index: number): string {
  const entry = entryOf(held, index);
  const parts: string[] = [];
  if (entry.pivot) parts.push(t("pivot"));
  if (entry.hurtbox) parts.push(t("hurtbox"));
  if (entry.hitbox) parts.push(t("hitbox"));
  const n = Object.keys(entry.points || {}).length;
  if (n) parts.push(tn(n, "{n} point", "{n} points"));
  return parts.join(" · ");
}
