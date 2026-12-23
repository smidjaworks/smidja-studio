// Flipping and turning a frame (canvas 2026-10-30, 11A + 11B): the arithmetic, over plain arrays.
// A transform is a spec and where it lands:
//
//   spec      { flip: "x" | "y" | null, angle }   a flip across (left-right, sprite-packer's `h`) or
//             down (`v`), then a turn by `angle` degrees, clockwise on screen
//   edges     "grow": the canvas grows to hold the turned frame (never shrinks); "crop": it keeps
//             its size and what turns out of it is cut off
//   canvas    { w, h } the frame lands on, centred; the set's size when the set grew (index.tsx
//             keeps every frame of a set one size: transforming.ts)
//
// A turn by a multiple of 90 degrees and a flip move whole pixels, so they undo exactly: two flips,
// or four quarter turns, give the frame back. Any other angle resamples, `nearest` (pixel art stays
// crisp) or `smooth` (bilinear, on premultiplied colour). Anchors and points follow the same map
// (`mapEntry`), in the frame's continuous coordinates, where a pixel's corner is a whole number.

import { clamp } from "../../../../lib/format.js";
import type { MarkBox, MarkEntry } from "../anchors.js";
import type { Frame, Pixels, Point } from "./types.js";

// The most a free turn is typed as, either way: once round.
export const MAX_ANGLE = 360;

export type Spec = { flip: "x" | "y" | null; angle: number };
export type Edges = "grow" | "crop";
export type Box = { w: number; h: number };

// Where a w x h frame lands: on W x H, turned about (cx, cy) and moved by (ox, oy).
export type Geometry = {
  w: number; h: number; W: number; H: number; cx: number; cy: number; ox: number; oy: number;
  cos: number; sin: number; fx: boolean; fy: boolean; exact: boolean;
};

const norm = (angle: number | string): number => ((Number(angle) % 360) + 360) % 360;

// Whether the turn moves whole pixels.
export const square = (angle: number): boolean => norm(angle) % 90 === 0;

// The flip across, the flip down, the turns: the specs the menus and keys name.
export const SPECS: Record<"flipX" | "flipY" | "left" | "right" | "half", Spec> = {
  flipX: { flip: "x", angle: 0 },
  flipY: { flip: "y", angle: 0 },
  left: { flip: null, angle: -90 },
  right: { flip: null, angle: 90 },
  half: { flip: null, angle: 180 },
};
export const turnBy = (angle: number | string | null): Spec => ({ flip: null, angle: Number(angle) || 0 });

// The least whole size at or over `x` that differs from `like` by an even number, so the turned
// frame's centre stays on the pixel grid and a small turn does not shift every pixel by a half.
function evenOver(x: number, like: number): number {
  let n = Math.ceil(x - 1e-6);
  if ((n - like) % 2) n++;
  return n;
}

// The frame's own size after the spec: a quarter turn swaps the sides, another angle grows to the
// turned box (each side at least as long as before); "crop" keeps the size.
export function ownSize(w: number, h: number, spec: Spec, edges: Edges): Box {
  if (edges === "crop") return { w, h };
  const a = norm(spec.angle);
  if (a % 90 === 0) return (a / 90) % 2 ? { w: h, h: w } : { w, h };
  const r = (a * Math.PI) / 180;
  const c = Math.abs(Math.cos(r));
  const s = Math.abs(Math.sin(r));
  return { w: Math.max(w, evenOver(w * c + h * s, w)), h: Math.max(h, evenOver(w * s + h * c, h)) };
}

// How a w x h frame lands under `spec`: on `canvas` (its own size when null), turned about `centre`
// (the frame's middle when null; a selection's middle, which stays where it is).
export function geometry(w: number, h: number, spec: Spec, edges: Edges, canvas: Box | null = null, centre: Point | null = null): Geometry {
  const own = ownSize(w, h, spec, edges);
  const W = canvas ? canvas.w : own.w;
  const H = canvas ? canvas.h : own.h;
  const cx = centre ? centre.x : w / 2;
  const cy = centre ? centre.y : h / 2;
  const ox = centre ? 0 : Math.floor((W - own.w) / 2) + own.w / 2 - cx;
  const oy = centre ? 0 : Math.floor((H - own.h) / 2) + own.h / 2 - cy;
  const a = norm(spec.angle);
  const r = (a * Math.PI) / 180;
  const exact = a % 90 === 0;
  return {
    w, h, W, H, cx, cy, ox, oy,
    cos: exact ? Math.round(Math.cos(r)) : Math.cos(r),
    sin: exact ? Math.round(Math.sin(r)) : Math.sin(r),
    fx: spec.flip === "x",
    fy: spec.flip === "y",
    exact,
  };
}

// A point of the frame where it lands on the new canvas.
export function forward(g: Geometry, x: number, y: number): [number, number] {
  if (g.fx) x = 2 * g.cx - x;
  if (g.fy) y = 2 * g.cy - y;
  const dx = x - g.cx;
  const dy = y - g.cy;
  return [g.cx + g.ox + dx * g.cos - dy * g.sin, g.cy + g.oy + dx * g.sin + dy * g.cos];
}

// The point of the frame a point of the new canvas came from.
function backward(g: Geometry, x: number, y: number): [number, number] {
  const dx = x - g.cx - g.ox;
  const dy = y - g.cy - g.oy;
  let px = g.cx + dx * g.cos + dy * g.sin;
  let py = g.cy - dx * g.sin + dy * g.cos;
  if (g.fx) px = 2 * g.cx - px;
  if (g.fy) py = 2 * g.cy - py;
  return [px, py];
}

// The pixel at (px, py) of `data`, whole, into `out` at `o`; nothing off the frame.
function nearestInto(out: Pixels, o: number, data: ArrayLike<number>, channels: number, g: Geometry, px: number, py: number): void {
  const sx = Math.floor(px);
  const sy = Math.floor(py);
  if (sx < 0 || sy < 0 || sx >= g.w || sy >= g.h) return;
  const i = (sy * g.w + sx) * channels;
  for (let c = 0; c < channels; c++) out[o + c] = data[i + c];
}

// The four pixels round (px, py), weighed, into `out` at `o`: colour by alpha on a 4-channel picture.
function bilinearInto(out: Pixels, o: number, data: ArrayLike<number>, channels: number, g: Geometry, px: number, py: number): void {
  const fx = px - 0.5;
  const fy = py - 0.5;
  const x0 = Math.floor(fx);
  const y0 = Math.floor(fy);
  const tx = fx - x0;
  const ty = fy - y0;
  const acc = [0, 0, 0, 0];
  for (let k = 0; k < 4; k++) {
    const sx = x0 + (k & 1);
    const sy = y0 + (k >> 1);
    if (sx < 0 || sy < 0 || sx >= g.w || sy >= g.h) continue;
    const weight = (k & 1 ? tx : 1 - tx) * (k >> 1 ? ty : 1 - ty);
    const i = (sy * g.w + sx) * channels;
    if (channels === 1) {
      acc[0] += data[i] * weight;
    } else {
      const a = (data[i + 3] / 255) * weight;
      acc[0] += data[i] * a;
      acc[1] += data[i + 1] * a;
      acc[2] += data[i + 2] * a;
      acc[3] += a;
    }
  }
  if (channels === 1) {
    out[o] = acc[0];
  } else if (acc[3] > 0) {
    out[o] = acc[0] / acc[3];
    out[o + 1] = acc[1] / acc[3];
    out[o + 2] = acc[2] / acc[3];
    out[o + 3] = acc[3] * 255;
  }
}

// `data` (w x h, `channels` a pixel) on the new canvas: each new pixel is read at the point it came
// from. Nearest takes the pixel there; smooth weighs the four round it, colour by alpha (a 4-channel
// picture), so a see-through neighbour never greys an edge. What came from off the frame is clear.
export function resample(data: ArrayLike<number>, channels: number, g: Geometry, smooth = false): Pixels {
  const { W, H } = g;
  const out = new Uint8ClampedArray(W * H * channels);
  const into = smooth && !g.exact ? bilinearInto : nearestInto;
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      const [px, py] = backward(g, x + 0.5, y + 0.5);
      into(out, (y * W + x) * channels, data, channels, g, px, py);
    }
  }
  return out;
}

// The frame record turned in place: its source and every layer land on the new canvas, and its size
// is the canvas's. The source is no longer the original, nor the key's: it is the turned picture.
export function transformFrame(frame: Frame, g: Geometry, smooth: boolean): void {
  frame.source = resample(frame.source, 4, g, smooth);
  for (const layer of frame.layers) layer.data = resample(layer.data, layer.data.length / (frame.width * frame.height), g, smooth);
  frame.width = g.W;
  frame.height = g.H;
  frame.sourceOp = { op: "transform" };
}

// A selection (0/1 a pixel) on the new canvas, whole pixels only.
export function moveMask(mask: Uint8Array, g: Geometry): Uint8Array {
  const out = resample(mask, 1, g, false);
  for (let i = 0; i < out.length; i++) out[i] = out[i] ? 1 : 0;
  return new Uint8Array(out);
}

// ---- anchors -------------------------------------------------------------------------------

const clampTo = (v: number, max: number): number => clamp(Math.round(v), 0, max);
const pairOn = (g: Geometry, p: number[]): number[] => {
  const [x, y] = forward(g, p[0], p[1]);
  return [clampTo(x, g.W), clampTo(y, g.H)];
};

// The outline of a capsule's box: two half circles of its narrower side joined by straight sides.
function capsuleOutline([x, y, w, h]: number[], sides: number): number[][] {
  const cx = x + w / 2;
  const cy = y + h / 2;
  const r = Math.min(w, h) / 2;
  const along = w >= h;
  const ends = along ? [[x + r, cy], [x + w - r, cy]] : [[cx, y + r], [cx, y + h - r]];
  const out: number[][] = [];
  const half = sides / 2;
  ends.forEach(([ex, ey], e) => {
    const start = along ? (e ? -Math.PI / 2 : Math.PI / 2) : e ? 0 : Math.PI;
    for (let k = 0; k <= half; k++) {
      const t = start + (Math.PI * k) / half;
      out.push([ex + r * Math.cos(t), ey + r * Math.sin(t)]);
    }
  });
  return out;
}

// The corners of a box's rectangle, an ellipse's or a capsule's outline, clockwise.
function outline(value: Exclude<MarkBox, { shape: "polygon" }>, sides = 16): number[][] {
  const [x, y, w, h] = Array.isArray(value) ? value : value.box;
  const shape = Array.isArray(value) ? "rect" : value.shape;
  if (shape === "rect") return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
  if (shape === "ellipse") {
    const cx = x + w / 2;
    const cy = y + h / 2;
    return Array.from({ length: sides }, (_, k) => {
      const t = (2 * Math.PI * k) / sides;
      return [cx + (w / 2) * Math.cos(t), cy + (h / 2) * Math.sin(t)];
    });
  }
  return capsuleOutline([x, y, w, h], sides);
}

// A rectangle (or a shaped box's) moved whole: a flip or a quarter turn keeps it one.
function mapSquare(g: Geometry, value: Exclude<MarkBox, { shape: "polygon" }>): MarkBox {
  const [x, y, w, h] = Array.isArray(value) ? value : value.box;
  const a = forward(g, x, y);
  const b = forward(g, x + w, y + h);
  const lo = [clampTo(Math.min(a[0], b[0]), g.W - 1), clampTo(Math.min(a[1], b[1]), g.H - 1)];
  const box = [lo[0], lo[1], Math.max(1, clampTo(Math.max(a[0], b[0]), g.W) - lo[0]), Math.max(1, clampTo(Math.max(a[1], b[1]), g.H) - lo[1])];
  return Array.isArray(value) ? box : { ...value, box };
}

// A box (anchors.ts: [x, y, w, h], {shape, box} or {shape: "polygon", points}) where the frame
// takes it. A flip or a quarter turn keeps its shape (a rectangle stays one, its sides swapped);
// any other turn makes it the polygon of its turned outline.
function mapBox(g: Geometry, value: MarkBox): MarkBox {
  if (!Array.isArray(value) && value.shape === "polygon") return { shape: "polygon", points: value.points.map((p) => pairOn(g, p)) };
  if (g.exact) return mapSquare(g, value);
  const points: number[][] = [];
  for (const p of outline(value).map((q) => pairOn(g, q))) {
    const last = points[points.length - 1];
    if (!last || last[0] !== p[0] || last[1] !== p[1]) points.push(p);
  }
  return { shape: "polygon", points };
}

// One frame's marks (anchors.ts entry: pivot, hurtbox, hitbox, points) where the frame takes them.
export function mapEntry(entry: MarkEntry, g: Geometry): MarkEntry {
  if (!entry) return entry;
  const out: MarkEntry = {};
  if (entry.pivot) out.pivot = pairOn(g, entry.pivot);
  if (entry.hurtbox) out.hurtbox = mapBox(g, entry.hurtbox);
  if (entry.hitbox) out.hitbox = mapBox(g, entry.hitbox);
  if (entry.points) out.points = Object.fromEntries(Object.entries(entry.points).map(([name, p]) => [name, pairOn(g, p)]));
  return out;
}
