// A drawing's strokes, with nothing drawn (board drawing canvas 2026-10-29): how a stroke is thinned
// when the pen lifts (points to a tenth, Ramer-Douglas-Peucker at about half a screen pixel), cut in
// pieces past the server's caps (vectors.py), put into the drawing being made or a new one, and
// rubbed out by the eraser. The board's ink as a whole stops at INK_MAX.
//
// On the server a drawing's strokes are a vector file of their own (lib/vectors.ts), the board
// holding its ref as `vector`; here they are the item's `strokes`. readBoard and the board's wire
// (boardWire, changeBoard: changes sent as operations, lib/sync/) turn one into the other, so the
// rest of the place only ever sees strokes. What is drawn is ink.tsx's.

import * as api from "../../lib/api.js";
import { clamp } from "../../lib/format.js";
import { loadVector, storeVector } from "../../lib/vectors.js";
import type { Entity, Op, Shape } from "../../lib/sync/ops.js";
import { CLIENT_ELSEWHERE, nextSeq } from "../../lib/sync/stream.js";
import type { Kept, Wire } from "../../lib/sync/synced_doc.js";
import { newId } from "./model.js";
import type { BoardDoc, BoardItem, InkItem, Pen, Point, Stroke } from "./model.js";

export const SIZES: Record<Pen, number[]> = { pen: [2, 4, 8], marker: [6, 10, 16], highlighter: [12, 20, 32] };
const STROKES_MAX = 500;
const STROKE_NUMBERS = 4000;
const INK_MAX = 400_000;
// How near (in board units) a stroke must start to the drawing being made to join it.
const NEAR = 160;
const PAD = 2;

// ---- the wire: strokes here, a vector ref there ----

// The server's board as the page holds it: each kind's fields are there, as board.py cleans them.
type WireBoard = Answer<"getBoardById">;
type WireItem = WireBoard["items"][number];

// A board with each drawing's strokes loaded; it fails whole if one cannot be, so a board is
// never shown (and saved) without a drawing's strokes.
const withStrokes = (doc: WireBoard): Promise<BoardDoc> => Promise.all(doc.items.map((it: WireItem) => (it.kind === "ink" && it.vector && !it.strokes
  ? loadVector(it.vector).then((vector) => { const { vector: _ref, ...rest } = it; return { ...rest, strokes: vector.strokes }; })
  : it)))
  // board.py's cleaner keeps only items whole for their kind, so each is a BoardItem.
  .then((items) => ({ ...doc, items: items as BoardItem[] }));

// A drawing's strokes stored (only when new) and named by their ref, as the server keeps it.
const withRef = (it: BoardItem): Promise<BoardItem | WireItem> => (it.kind === "ink" && it.strokes
  ? storeVector({ vw: it.vw, vh: it.vh, strokes: it.strokes }).then((ref) => { const { strokes: _strokes, ...rest } = it; return { ...rest, vector: ref }; })
  : Promise.resolve(it));

// A board's collections, as lib/sync/ops.ts changes them.
export const BOARD_SHAPE: Shape = { collections: ["items", "edges"] };

// An operation as it is sent: a drawing put whole, or its strokes changed, goes by its ref.
function wireOp(op: Op, local: BoardDoc): Promise<Op> {
  if (op.op === "put" && op.coll === "items") return withRef(op.entity as unknown as BoardItem).then((entity) => ({ ...op, entity: entity as unknown as Entity }));
  if (op.op !== "set" || op.coll !== "items" || !("strokes" in op.fields)) return Promise.resolve(op);
  const item = local.items.find((it) => it.id === op.id);
  if (!item || item.kind !== "ink") return Promise.resolve(op);
  const { strokes: _strokes, ...fields } = op.fields;
  return storeVector({ vw: item.vw, vh: item.vh, strokes: item.strokes }).then((ref) => ({ ...op, fields: { ...fields, vector: ref } }));
}

const wireOps = (ops: ReadonlyArray<Op>, local: BoardDoc): Promise<Op[]> => Promise.all(ops.map((op) => wireOp(op, local)));

// The server's answer as the page keeps it: strokes loaded, and only the board's own collections.
const keptOf = (answer: WireBoard): Promise<Kept<BoardDoc>> => withStrokes(answer)
  .then((doc) => ({ doc: { items: doc.items, edges: doc.edges }, rev: answer.rev ?? 0, scope: answer.scope ?? "" }));

export const readBoard = (id: string): Promise<BoardDoc> => api.board.read(id).then(keptOf).then((kept) => kept.doc);

// How the board shown is read and changed (lib/sync/synced_doc.ts).
export const boardWire = (id: string): Wire<BoardDoc> => ({
  read: () => api.board.read(id).then(keptOf),
  send: (batch, local) => wireOps(batch.ops, local)
    .then((ops) => api.board.change(id, { ...batch, ops } as BodyOf<"changeBoardById">))
    .then(keptOf),
});

// Changes to a board not shown (things moved or copied there, or put back, a late answer), as their
// own batch and their own writer's, so the board shown again by then hears them.
export const changeBoard = (id: string, ops: ReadonlyArray<Op>, local: BoardDoc): Promise<BoardDoc> => wireOps(ops, local)
  .then((sent) => api.board.change(id, { v: 1, client: CLIENT_ELSEWHERE, seq: nextSeq(), ops: sent } as BodyOf<"changeBoardById">))
  .then(keptOf).then((kept) => kept.doc);

// ---- strokes into drawings ----

const tenth = (value: number): number => Math.round(value * 10) / 10;

// The distance from (x, y) to the segment from (ax, ay) to (bx, by).
function offSegment(ax: number, ay: number, bx: number, by: number, x: number, y: number): number {
  const dx = bx - ax, dy = by - ay;
  const len = dx * dx + dy * dy;
  const u = len ? clamp(((x - ax) * dx + (y - ay) * dy) / len, 0, 1) : 0;
  return Math.hypot(ax + u * dx - x, ay + u * dy - y);
}

// The point index farthest from the segment a…b, past `tolerance`, or -1. The segment, not its
// line: a loop closed on its first point has no line, and a stroke drawn back over itself runs past it.
function farthest(points: ReadonlyArray<number>, a: number, b: number, tolerance: number): number {
  const ax = points[2 * a], ay = points[2 * a + 1], bx = points[2 * b], by = points[2 * b + 1];
  let far = -1, most = tolerance;
  for (let i = a + 1; i < b; i++) {
    const d = offSegment(ax, ay, bx, by, points[2 * i], points[2 * i + 1]);
    if (d > most) { most = d; far = i; }
  }
  return far;
}

// The points kept of what the pointer went through: thinned by `tolerance` (board units), to a tenth.
export function thin(points: ReadonlyArray<number>, tolerance: number): number[] {
  const count = points.length / 2;
  if (count <= 2) return points.map(tenth);
  const keep = new Uint8Array(count);
  keep[0] = keep[count - 1] = 1;
  const stack: [number, number][] = [[0, count - 1]];
  while (stack.length) {
    const [a, b] = stack.pop() as [number, number]; // the loop runs while the stack holds one
    const far = farthest(points, a, b, tolerance);
    if (far >= 0) { keep[far] = 1; stack.push([a, far], [far, b]); }
  }
  const out: number[] = [];
  for (let i = 0; i < count; i++) if (keep[i]) out.push(tenth(points[2 * i]), tenth(points[2 * i + 1]));
  return out;
}

// A stroke too long for one is cut into pieces that overlap by a point.
function pieces(stroke: Stroke): Stroke[] {
  const points = stroke.points;
  if (points.length <= STROKE_NUMBERS) return [stroke];
  const out: Stroke[] = [];
  for (let at = 0; at < points.length - 2; at += STROKE_NUMBERS - 2) {
    const part: Stroke = { ...stroke, points: points.slice(at, at + STROKE_NUMBERS) };
    if (stroke.pressure) part.pressure = stroke.pressure.slice(at / 2, (at + STROKE_NUMBERS) / 2);
    out.push(part);
  }
  return out;
}

type Box = { x0: number; y0: number; x1: number; y1: number };

function boxOf(points: ReadonlyArray<number>, pad: number): Box {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (let i = 0; i < points.length; i += 2) {
    x0 = Math.min(x0, points[i]); x1 = Math.max(x1, points[i]);
    y0 = Math.min(y0, points[i + 1]); y1 = Math.max(y1, points[i + 1]);
  }
  return { x0: x0 - pad, y0: y0 - pad, x1: x1 + pad, y1: y1 + pad };
}

const numbersIn = (it: InkItem): number => it.strokes.reduce((n, stroke) => n + stroke.points.length, 0);
// How many numbers of points the board's drawings hold.
const inkOf = (items: ReadonlyArray<BoardItem>): number => items.reduce((n, it) => n + (it.kind === "ink" ? numbersIn(it) : 0), 0);

// Whether a stroke whose box is `box` (board units) lands near the drawing `it`.
const near = (it: InkItem, box: Box): boolean =>
  box.x0 < it.x + it.w + NEAR && box.x1 > it.x - NEAR && box.y0 < it.y + it.h + NEAR && box.y1 > it.y - NEAR;

// A new drawing holding the stroke, its points on the board.
function drawingOf(stroke: Stroke): InkItem {
  const box = boxOf(stroke.points, stroke.size / 2 + PAD);
  const w = Math.max(8, box.x1 - box.x0);
  const h = Math.max(8, box.y1 - box.y0);
  const points = stroke.points.map((value, i) => tenth(value - (i % 2 ? box.y0 : box.x0)));
  return { id: newId(), kind: "ink", x: Math.round(box.x0), y: Math.round(box.y0), w: Math.round(w), h: Math.round(h),
    vw: Math.round(w), vh: Math.round(h), strokes: [{ ...stroke, points }] };
}

// The drawing `it` with the stroke (points on the board) in it, its box grown to hold it.
function withStroke(it: InkItem, stroke: Stroke): InkItem {
  const sx = it.w / it.vw;
  const sy = it.h / it.vh;
  const local = stroke.points.map((value, i) => (i % 2 ? (value - it.y) / sy : (value - it.x) / sx));
  const box = boxOf(local, stroke.size / 2 + PAD);
  const x0 = Math.min(0, box.x0), y0 = Math.min(0, box.y0);
  const x1 = Math.max(it.vw, box.x1), y1 = Math.max(it.vh, box.y1);
  const shift = (points: number[]) => points.map((value, i) => tenth(value - (i % 2 ? y0 : x0)));
  const strokes = (x0 || y0) ? it.strokes.map((old) => ({ ...old, points: shift(old.points) })) : it.strokes;
  return { ...it, x: Math.round(it.x + x0 * sx), y: Math.round(it.y + y0 * sy), w: Math.round((x1 - x0) * sx), h: Math.round((y1 - y0) * sy),
    vw: Math.round(x1 - x0), vh: Math.round(y1 - y0), strokes: [...strokes, { ...stroke, points: shift(local) }] };
}

type PutStroke = { items: BoardItem[]; into: string };

// Where a finished stroke goes: `items` with it in, and the drawing it went into. `into` is the
// drawing the pen is drawing into (its session's, or the one chosen with *draw into*), `forced`
// when it was chosen; null when the board holds all the ink it can.
export function putStroke(items: BoardItem[], stroke: Stroke, into: string | null, forced: boolean): PutStroke | null {
  const parts = pieces(stroke);
  if (inkOf(items) + parts.reduce((n, part) => n + part.points.length, 0) > INK_MAX) return null;
  let next = items;
  let at = into;
  for (const part of parts) {
    const box = boxOf(part.points, 0);
    const it = next.find((x): x is InkItem => x.id === at && x.kind === "ink");
    if (it && it.strokes.length < STROKES_MAX && (forced || near(it, box))) {
      const grown = withStroke(it, part);
      next = next.map((x) => (x.id === it.id ? grown : x));
    } else {
      const made = drawingOf(part);
      next = [...next, made];
      at = made.id;
    }
  }
  return { items: next, into: at as string }; // at least one piece went somewhere, so `at` names a drawing
}

// The distance from (x, y) to the segment from point i to point i + 1 of `points`.
const toSegment = (points: ReadonlyArray<number>, i: number, x: number, y: number): number =>
  offSegment(points[i], points[i + 1], points[i + 2], points[i + 3], x, y);

type Reach = { x: number; y: number; r: number };

// A shorter bite than this (in the drawing's units) is none: a cut's own end, a tenth inside the reach.
const BITE_MIN = 0.3;

// The part of the segment from point i to point i + 1 inside the eraser's reach, as two places
// along it (0 its start, 1 its end), or null.
function biteOf(points: ReadonlyArray<number>, i: number, reach: Reach): [number, number] | null {
  const ax = points[i] - reach.x, ay = points[i + 1] - reach.y;
  const dx = points[i + 2] - points[i], dy = points[i + 3] - points[i + 1];
  const len = dx * dx + dy * dy;
  const off = ax * ax + ay * ay - reach.r * reach.r;
  if (!len) return off <= 0 ? [0, 1] : null;
  const along = ax * dx + ay * dy;
  const inner = along * along - len * off;
  if (inner <= 0) return null;
  const from = clamp((-along - Math.sqrt(inner)) / len, 0, 1), to = clamp((-along + Math.sqrt(inner)) / len, 0, 1);
  return to > from ? [from, to] : null;
}

// The stroke's pieces out of the eraser's reach, each a stroke of its own: a segment is split where
// it enters and leaves the reach, so a straight line of two points is cut like a dense one. Null
// when nothing of it is in reach.
function cutOut(stroke: Stroke, reach: Reach): Stroke[] | null {
  const { points, pressure } = stroke;
  if (points.length < 4) return Math.hypot(points[0] - reach.x, points[1] - reach.y) <= reach.r ? [] : null;
  const out: Stroke[] = [];
  let run: number[] = [], press: number[] = [], bitten = 0;
  const put = (i: number, at: number): void => {
    run.push(tenth(points[i] + (points[i + 2] - points[i]) * at), tenth(points[i + 1] + (points[i + 3] - points[i + 1]) * at));
    if (pressure) press.push(Math.round((pressure[i / 2] + (pressure[i / 2 + 1] - pressure[i / 2]) * at) * 100) / 100);
  };
  const flush = (): void => {
    const isDot = run.length === 4 && run[0] === run[2] && run[1] === run[3];
    if (run.length >= 4 && !isDot) out.push({ ...stroke, points: run, ...(pressure ? { pressure: press } : {}) });
    run = []; press = [];
  };
  for (let i = 0; i + 2 < points.length; i += 2) {
    const bite = biteOf(points, i, reach);
    if (!run.length && !(bite && bite[0] === 0)) put(i, 0);
    if (!bite) { put(i, 1); continue; }
    const [from, to] = bite;
    const length = Math.hypot(points[i + 2] - points[i], points[i + 3] - points[i + 1]);
    bitten += length ? (to - from) * length : BITE_MIN;
    if (from > 0) put(i, from);
    flush();
    if (to < 1) { put(i, to); put(i, 1); }
  }
  flush();
  return bitten < BITE_MIN ? null : out;
}

// A drawing's strokes with what the eraser at (lx, ly) in its own box, reaching `r` on the board,
// takes off; null when it takes off nothing.
function erased(it: InkItem, lx: number, ly: number, r: number, cut: boolean): Stroke[] | null {
  const scale = Math.min(it.w / it.vw, it.h / it.vh);
  const strokes: Stroke[] = [];
  let isTouched = false;
  for (const stroke of it.strokes) {
    const reach = r / scale + stroke.size / 2;
    if (cut) {
      const parts = cutOut(stroke, { x: lx, y: ly, r: reach });
      if (parts) isTouched = true;
      strokes.push(...(parts ?? [stroke]));
      continue;
    }
    const isHit = (i: number) => Math.hypot(stroke.points[i] - lx, stroke.points[i + 1] - ly) <= reach;
    const touches = stroke.points.some((_, i) => i % 2 === 0
      && (isHit(i) || (i + 2 < stroke.points.length && toSegment(stroke.points, i, lx, ly) <= reach)));
    if (touches) isTouched = true; else strokes.push(stroke);
  }
  return isTouched ? strokes : null;
}

const beyond = (it: BoardItem, p: Point, r: number): boolean =>
  p.x < it.x - r || p.x > it.x + it.w + r || p.y < it.y - r || p.y > it.y + it.h + r;

// The drawings with what the eraser at `p` (board units, `r` its reach) touches taken off: a whole
// stroke, or with `cut` only what of it is in reach, the stroke left in pieces. A drawing left with no
// strokes goes. Answers the items, or the same array when nothing was touched.
export function erase(items: BoardItem[], p: Point, r: number, cut: boolean): BoardItem[] {
  let isChanged = false;
  const out: BoardItem[] = [];
  for (const it of items) {
    if (it.kind !== "ink" || beyond(it, p, r)) { out.push(it); continue; }
    const strokes = erased(it, (p.x - it.x) / (it.w / it.vw), (p.y - it.y) / (it.h / it.vh), r, cut);
    if (!strokes) { out.push(it); continue; }
    isChanged = true;
    if (strokes.length) out.push({ ...it, strokes });
  }
  return isChanged ? out : items;
}
