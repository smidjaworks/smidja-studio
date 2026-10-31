"use strict";

// Flipping and turning a frame (canvas 2026-10-30, 11A + 11B): the arithmetic, over plain arrays.
// A transform is a spec and where it lands:
//
//   spec      { flip: "x" | "y" | null, angle }   a flip across (left-right, sprite-packer's `h`) or
//             down (`v`), then a turn by `angle` degrees, clockwise on screen
//   edges     "grow": the canvas grows to hold the turned frame (never shrinks); "crop": it keeps
//             its size and what turns out of it is cut off
//   canvas    { w, h } the frame lands on, centred; the set's size when the set grew (index.js
//             keeps every frame of a set one size: transforming.js)
//
// A turn by a multiple of 90 degrees and a flip move whole pixels, so they undo exactly: two flips,
// or four quarter turns, give the frame back. Any other angle resamples, `nearest` (pixel art stays
// crisp) or `smooth` (bilinear, on premultiplied colour). Anchors and points follow the same map
// (`mapEntry`), in the frame's continuous coordinates, where a pixel's corner is a whole number.

const norm = (angle) => ((Number(angle) % 360) + 360) % 360;

// Whether the turn moves whole pixels.
export const square = (angle) => norm(angle) % 90 === 0;

// The flip across, the flip down, the turns: the specs the menus and keys name.
export const SPECS = {
  flipX: { flip: "x", angle: 0 },
  flipY: { flip: "y", angle: 0 },
  left: { flip: null, angle: -90 },
  right: { flip: null, angle: 90 },
  half: { flip: null, angle: 180 },
};
export const turnBy = (angle) => ({ flip: null, angle: Number(angle) || 0 });

// The least whole size at or over `x` that differs from `like` by an even number, so the turned
// frame's centre stays on the pixel grid and a small turn does not shift every pixel by a half.
function evenOver(x, like) {
  let n = Math.ceil(x - 1e-6);
  if ((n - like) % 2) n++;
  return n;
}

// The frame's own size after the spec: a quarter turn swaps the sides, another angle grows to the
// turned box (each side at least as long as before); "crop" keeps the size.
export function ownSize(w, h, spec, edges) {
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
export function geometry(w, h, spec, edges, canvas = null, centre = null) {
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
export function forward(g, x, y) {
  if (g.fx) x = 2 * g.cx - x;
  if (g.fy) y = 2 * g.cy - y;
  const dx = x - g.cx;
  const dy = y - g.cy;
  return [g.cx + g.ox + dx * g.cos - dy * g.sin, g.cy + g.oy + dx * g.sin + dy * g.cos];
}

// The point of the frame a point of the new canvas came from.
function backward(g, x, y) {
  const dx = x - g.cx - g.ox;
  const dy = y - g.cy - g.oy;
  let px = g.cx + dx * g.cos + dy * g.sin;
  let py = g.cy - dx * g.sin + dy * g.cos;
  if (g.fx) px = 2 * g.cx - px;
  if (g.fy) py = 2 * g.cy - py;
  return [px, py];
}

// `data` (w x h, `channels` a pixel) on the new canvas: each new pixel is read at the point it came
// from. Nearest takes the pixel there; smooth weighs the four round it, colour by alpha (a 4-channel
// picture), so a see-through neighbour never greys an edge. What came from off the frame is clear.
export function resample(data, channels, g, smooth = false) {
  const { w, h, W, H } = g;
  const out = new Uint8ClampedArray(W * H * channels);
  const bilinear = smooth && !g.exact;
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      const [px, py] = backward(g, x + 0.5, y + 0.5);
      const o = (y * W + x) * channels;
      if (!bilinear) {
        const sx = Math.floor(px);
        const sy = Math.floor(py);
        if (sx < 0 || sy < 0 || sx >= w || sy >= h) continue;
        const i = (sy * w + sx) * channels;
        for (let c = 0; c < channels; c++) out[o + c] = data[i + c];
        continue;
      }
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
        if (sx < 0 || sy < 0 || sx >= w || sy >= h) continue;
        const weight = (k & 1 ? tx : 1 - tx) * (k >> 1 ? ty : 1 - ty);
        const i = (sy * w + sx) * channels;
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
  }
  return out;
}

// The frame record turned in place: its source and every layer land on the new canvas, and its size
// is the canvas's. The source is no longer the original, nor the key's: it is the turned picture.
export function transformFrame(frame, g, smooth) {
  frame.source = resample(frame.source, 4, g, smooth);
  for (const layer of frame.layers) layer.data = resample(layer.data, layer.data.length / (frame.width * frame.height), g, smooth);
  frame.width = g.W;
  frame.height = g.H;
  frame.sourceOp = { op: "transform" };
}

// A selection (0/1 a pixel) on the new canvas, whole pixels only.
export function moveMask(mask, g) {
  const out = resample(mask, 1, g, false);
  for (let i = 0; i < out.length; i++) out[i] = out[i] ? 1 : 0;
  return new Uint8Array(out);
}

// ---- anchors -------------------------------------------------------------------------------

const clampTo = (v, max) => Math.max(0, Math.min(max, Math.round(v)));
const pairOn = (g, p) => {
  const [x, y] = forward(g, p[0], p[1]);
  return [clampTo(x, g.W), clampTo(y, g.H)];
};

// The corners of a box's rectangle, an ellipse's or a capsule's outline, clockwise.
function outline(value, sides = 16) {
  const [x, y, w, h] = Array.isArray(value) ? value : value.box;
  const shape = Array.isArray(value) ? "rect" : value.shape;
  if (shape === "rect") return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
  const cx = x + w / 2;
  const cy = y + h / 2;
  if (shape === "ellipse") {
    return Array.from({ length: sides }, (_, k) => {
      const t = (2 * Math.PI * k) / sides;
      return [cx + (w / 2) * Math.cos(t), cy + (h / 2) * Math.sin(t)];
    });
  }
  // A capsule: two half circles of its narrower side joined by straight sides.
  const r = Math.min(w, h) / 2;
  const along = w >= h;
  const ends = along ? [[x + r, cy], [x + w - r, cy]] : [[cx, y + r], [cx, y + h - r]];
  const out = [];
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

// A box (anchors.js: [x, y, w, h], {shape, box} or {shape: "polygon", points}) where the frame
// takes it. A flip or a quarter turn keeps its shape (a rectangle stays one, its sides swapped);
// any other turn makes it the polygon of its turned outline.
function mapBox(g, value) {
  if (!Array.isArray(value) && value.shape === "polygon") return { shape: "polygon", points: value.points.map((p) => pairOn(g, p)) };
  if (g.exact) {
    const [x, y, w, h] = Array.isArray(value) ? value : value.box;
    const a = forward(g, x, y);
    const b = forward(g, x + w, y + h);
    const lo = [clampTo(Math.min(a[0], b[0]), g.W - 1), clampTo(Math.min(a[1], b[1]), g.H - 1)];
    const box = [lo[0], lo[1], Math.max(1, clampTo(Math.max(a[0], b[0]), g.W) - lo[0]), Math.max(1, clampTo(Math.max(a[1], b[1]), g.H) - lo[1])];
    return Array.isArray(value) ? box : { ...value, box };
  }
  const points = [];
  for (const p of outline(value).map((q) => pairOn(g, q))) {
    const last = points[points.length - 1];
    if (!last || last[0] !== p[0] || last[1] !== p[1]) points.push(p);
  }
  return { shape: "polygon", points };
}

// One frame's marks (anchors.js entry: pivot, hurtbox, hitbox, points) where the frame takes them.
export function mapEntry(entry, g) {
  if (!entry) return entry;
  const out = {};
  if (entry.pivot) out.pivot = pairOn(g, entry.pivot);
  for (const kind of ["hurtbox", "hitbox"]) if (entry[kind]) out[kind] = mapBox(g, entry[kind]);
  if (entry.points) out.points = Object.fromEntries(Object.entries(entry.points).map(([name, p]) => [name, pairOn(g, p)]));
  return out;
}
