"use strict";

// Drawing on the board (board drawing canvas 2026-10-29, B + D + S): the pen lives in the dock,
// which turns into its bar while it is held (PenBar); what is drawn is a thing of the kind `ink`
// (kinds.js), one per pen session: a stroke joins the drawing being made when it lands near it,
// else starts another. A drawing keeps its strokes as points inside its own box (`vw` × `vh`, an
// SVG viewBox), so it moves, groups and relates like any thing and a resize scales it.
//
// A stroke is thinned when the pen lifts (points to a tenth, Ramer-Douglas-Peucker at about half a
// screen pixel). The caps are the server's (vectors.py): a stroke past them is cut in pieces, a
// drawing past them is followed by another, and the board's ink as a whole stops at INK_MAX.
//
// On the server a drawing's strokes are a vector file of their own (lib/vectors.js), the board
// holding its ref as `vector`; here they are the item's `strokes`. readBoard and saveBoard turn
// one into the other, so the rest of the place only ever sees strokes.

import { html } from "../../lib/html.js";
import { Segmented } from "../../ui/toggles.js";
import { ColorBox } from "../../ui/color_box.js";
import { keyOf } from "../../lib/keymap.js";
import { IconBrush, IconEraser, IconHighlighter, IconPencil } from "../../ui/icons.js";
import { newId } from "./kinds.js";
import * as api from "../../lib/api.js";
import { loadVector, storeVector } from "../../lib/vectors.js";
import { t, tw, w } from "../../lib/i18n.js";

export const PENS = ["pen", "marker", "highlighter"];
export const SIZES = { pen: [2, 4, 8], marker: [6, 10, 16], highlighter: [12, 20, 32] };
export const STROKES_MAX = 500;
export const STROKE_NUMBERS = 4000;
export const INK_MAX = 400_000;
// How near (in board units) a stroke must start to the drawing being made to join it.
const NEAR = 160;
const PAD = 2;

// ---- the wire: strokes here, a vector ref there ----

// A board with each drawing's strokes loaded; it fails whole if one cannot be, so a board is
// never shown (and saved) without a drawing's strokes.
const withStrokes = (doc) => Promise.all(doc.items.map((it) => (it.kind === "ink" && it.vector && !it.strokes
  ? loadVector(it.vector).then((v) => { const { vector: _ref, ...rest } = it; return { ...rest, strokes: v.strokes }; })
  : it))).then((items) => ({ ...doc, items }));

// A board as it is sent: each drawing's strokes stored (only when new) and named by their ref.
const withRefs = (doc) => Promise.all(doc.items.map((it) => (it.kind === "ink" && it.strokes
  ? storeVector({ vw: it.vw, vh: it.vh, strokes: it.strokes }).then((ref) => { const { strokes: _s, ...rest } = it; return { ...rest, vector: ref }; })
  : it))).then((items) => ({ ...doc, items }));

export const readBoard = (id) => api.board.read(id).then(withStrokes);
export const saveBoard = (id, doc) => withRefs(doc).then((sent) => api.board.save(id, sent));

// ---- what is drawn ----

// A stroke's path, smoothed through the midpoints of its points.
export function pathOf(p) {
  if (p.length < 4) return `M${p[0]} ${p[1]}l0.01 0`;
  let d = `M${p[0]} ${p[1]}`;
  for (let i = 2; i < p.length - 2; i += 2) d += `Q${p[i]} ${p[i + 1]} ${(p[i] + p[i + 2]) / 2} ${(p[i + 1] + p[i + 3]) / 2}`;
  return d + `L${p[p.length - 2]} ${p[p.length - 1]}`;
}

const look = (s) => ({
  stroke: s.colour,
  "stroke-width": s.size,
  "stroke-opacity": s.pen === "highlighter" ? 0.35 : 1,
  "stroke-linecap": s.pen === "highlighter" ? "butt" : "round",
});

// One stroke: a path, or, with a pen tablet's pressure, a segment for each step at its width.
export function Stroke({ s }) {
  const a = look(s);
  if (!s.pressure) return html`<path d=${pathOf(s.points)} fill="none" stroke-linejoin="round" ...${a} />`;
  const p = s.points;
  const out = [];
  for (let i = 0; i < p.length - 2; i += 2) {
    const at = (s.pressure[i / 2] + s.pressure[i / 2 + 1]) / 2;
    out.push(html`<line key=${i} x1=${p[i]} y1=${p[i + 1]} x2=${p[i + 2]} y2=${p[i + 3]} ...${a}
      stroke-width=${s.size * (0.3 + 1.4 * at)} stroke-linecap="round" />`);
  }
  return html`<g>${out}</g>`;
}

// Highlighters under the rest, each group in the order drawn.
const ordered = (strokes) => [...strokes.filter((s) => s.pen === "highlighter"), ...strokes.filter((s) => s.pen !== "highlighter")];

// What is drawn in a drawing's frame.
export function Ink({ item }) {
  return html`<svg class="bd-ink-art" viewBox=${`0 0 ${item.vw} ${item.vh}`} preserveAspectRatio="none" aria-hidden="true">
    ${ordered(item.strokes).map((s, i) => html`<${Stroke} key=${i} s=${s} />`)}
  </svg>`;
}

// ---- strokes into drawings ----

// The points kept of what the pointer went through: thinned by `tolerance` (board units), to a tenth.
export function thin(points, tolerance) {
  const n = points.length / 2;
  if (n <= 2) return points.map((v) => Math.round(v * 10) / 10);
  const keep = new Uint8Array(n);
  keep[0] = keep[n - 1] = 1;
  const stack = [[0, n - 1]];
  while (stack.length) {
    const [a, b] = stack.pop();
    const ax = points[2 * a], ay = points[2 * a + 1], bx = points[2 * b], by = points[2 * b + 1];
    const len = Math.hypot(bx - ax, by - ay) || 1;
    let far = -1, most = tolerance;
    for (let i = a + 1; i < b; i++) {
      const d = Math.abs((bx - ax) * (ay - points[2 * i + 1]) - (ax - points[2 * i]) * (by - ay)) / len;
      if (d > most) { most = d; far = i; }
    }
    if (far >= 0) { keep[far] = 1; stack.push([a, far], [far, b]); }
  }
  const out = [];
  for (let i = 0; i < n; i++) if (keep[i]) out.push(Math.round(points[2 * i] * 10) / 10, Math.round(points[2 * i + 1] * 10) / 10);
  return out;
}

// A stroke too long for one is cut into pieces that overlap by a point.
export function pieces(stroke) {
  const p = stroke.points;
  if (p.length <= STROKE_NUMBERS) return [stroke];
  const out = [];
  for (let at = 0; at < p.length - 2; at += STROKE_NUMBERS - 2) {
    const part = { ...stroke, points: p.slice(at, at + STROKE_NUMBERS) };
    if (stroke.pressure) part.pressure = stroke.pressure.slice(at / 2, (at + STROKE_NUMBERS) / 2);
    out.push(part);
  }
  return out;
}

function boxOf(points, pad) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (let i = 0; i < points.length; i += 2) {
    x0 = Math.min(x0, points[i]); x1 = Math.max(x1, points[i]);
    y0 = Math.min(y0, points[i + 1]); y1 = Math.max(y1, points[i + 1]);
  }
  return { x0: x0 - pad, y0: y0 - pad, x1: x1 + pad, y1: y1 + pad };
}

const numbersIn = (it) => it.strokes.reduce((n, s) => n + s.points.length, 0);
// How many numbers of points the board's drawings hold.
export const inkOf = (items) => items.reduce((n, it) => n + (it.kind === "ink" ? numbersIn(it) : 0), 0);

// Whether a stroke whose box is `b` (board units) lands near the drawing `it`.
const near = (it, b) => b.x0 < it.x + it.w + NEAR && b.x1 > it.x - NEAR && b.y0 < it.y + it.h + NEAR && b.y1 > it.y - NEAR;

// A new drawing holding the stroke `s`, its points on the board.
function drawingOf(s) {
  const b = boxOf(s.points, s.size / 2 + PAD);
  const w = Math.max(8, b.x1 - b.x0);
  const h = Math.max(8, b.y1 - b.y0);
  const points = s.points.map((v, i) => Math.round((v - (i % 2 ? b.y0 : b.x0)) * 10) / 10);
  return { id: newId(), kind: "ink", x: Math.round(b.x0), y: Math.round(b.y0), w: Math.round(w), h: Math.round(h),
    vw: Math.round(w), vh: Math.round(h), strokes: [{ ...s, points }] };
}

// The drawing `it` with the stroke `s` (points on the board) in it, its box grown to hold it.
function withStroke(it, s) {
  const sx = it.w / it.vw;
  const sy = it.h / it.vh;
  const local = s.points.map((v, i) => (i % 2 ? (v - it.y) / sy : (v - it.x) / sx));
  const b = boxOf(local, s.size / 2 + PAD);
  const x0 = Math.min(0, b.x0), y0 = Math.min(0, b.y0);
  const x1 = Math.max(it.vw, b.x1), y1 = Math.max(it.vh, b.y1);
  const shift = (p) => p.map((v, i) => Math.round((v - (i % 2 ? y0 : x0)) * 10) / 10);
  const strokes = (x0 || y0) ? it.strokes.map((old) => ({ ...old, points: shift(old.points) })) : it.strokes;
  return { ...it, x: Math.round(it.x + x0 * sx), y: Math.round(it.y + y0 * sy), w: Math.round((x1 - x0) * sx), h: Math.round((y1 - y0) * sy),
    vw: Math.round(x1 - x0), vh: Math.round(y1 - y0), strokes: [...strokes, { ...s, points: shift(local) }] };
}

// Where a finished stroke goes: `items` with it in, and the drawing it went into. `into` is the
// drawing the pen is drawing into (its session's, or the one chosen with *draw into*), `forced`
// when it was chosen; null when the board holds all the ink it can.
export function putStroke(items, stroke, into, forced) {
  const parts = pieces(stroke);
  if (inkOf(items) + parts.reduce((n, s) => n + s.points.length, 0) > INK_MAX) return null;
  let next = items;
  let at = into;
  for (const s of parts) {
    const b = boxOf(s.points, 0);
    const it = next.find((x) => x.id === at && x.kind === "ink");
    if (it && it.strokes.length < STROKES_MAX && (forced || near(it, b))) {
      const grown = withStroke(it, s);
      next = next.map((x) => (x.id === it.id ? grown : x));
    } else {
      const made = drawingOf(s);
      next = [...next, made];
      at = made.id;
    }
  }
  return { items: next, into: at };
}

// The drawings with what the eraser at `p` (board units, `r` its reach) touches taken off: a whole
// stroke, or with `cut` only the points in reach, the stroke left in pieces. A drawing left with no
// strokes goes. Answers the items, or the same array when nothing was touched.
export function erase(items, p, r, cut) {
  let changed = false;
  const out = [];
  for (const it of items) {
    if (it.kind !== "ink" || p.x < it.x - r || p.x > it.x + it.w + r || p.y < it.y - r || p.y > it.y + it.h + r) { out.push(it); continue; }
    const sx = it.w / it.vw;
    const sy = it.h / it.vh;
    const lx = (p.x - it.x) / sx;
    const ly = (p.y - it.y) / sy;
    const strokes = [];
    let here = false;
    for (const s of it.strokes) {
      const reach = r / Math.min(sx, sy) + s.size / 2;
      const hit = (i) => Math.hypot(s.points[i] - lx, s.points[i + 1] - ly) <= reach;
      const touched = s.points.some((_, i) => i % 2 === 0 && (hit(i) || (i + 2 < s.points.length && toSegment(s.points, i, lx, ly) <= reach)));
      if (!touched) { strokes.push(s); continue; }
      changed = here = true;
      if (!cut) continue;
      let run = [], press = [];
      const flush = () => {
        if (run.length >= 4) strokes.push({ ...s, points: run, ...(s.pressure ? { pressure: press } : {}) });
        run = []; press = [];
      };
      for (let i = 0; i < s.points.length; i += 2) {
        if (hit(i)) flush();
        else { run.push(s.points[i], s.points[i + 1]); if (s.pressure) press.push(s.pressure[i / 2]); }
      }
      flush();
    }
    if (strokes.length) out.push(here ? { ...it, strokes } : it);
  }
  return changed ? out : items;
}

function toSegment(p, i, x, y) {
  const ax = p[i], ay = p[i + 1], bx = p[i + 2], by = p[i + 3];
  const dx = bx - ax, dy = by - ay;
  const len = dx * dx + dy * dy;
  const u = len ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / len)) : 0;
  return Math.hypot(ax + u * dx - x, ay + u * dy - y);
}

// ---- the pen's bar ----

const TOOLS = [
  { value: "pen", icon: IconPencil, label: w("pen"), key: "pen" },
  { value: "marker", icon: IconBrush, label: w("marker"), key: "marker" },
  { value: "highlighter", icon: IconHighlighter, label: w("highlighter"), key: "highlighter" },
  { value: "eraser", icon: IconEraser, label: w("eraser"), key: "eraser" },
];
const tip = (label, id) => {
  const k = keyOf("board.pen", id);
  return k ? `${label} · ${k}` : label;
};
const dot = (px) => html`<span class="bd-pen-dot" style=${`width:${px}px;height:${px}px`}></span>`;

// The dock while the pen is held: the tool, its colour (the board's colours beside the picker),
// its width, and *done*. `pen` is {tool, colour, size: 0 | 1 | 2}; `onPen(patch)` changes it.
export function PenBar({ pen, colours, onPen, onDone }) {
  return html`<div class="bd-dock bd-pen-bar" role="toolbar" aria-label=${t("the pen")}>
    <${Segmented} label=${t("draw with")} value=${pen.tool} onChange=${(tool) => onPen({ tool })}
      options=${TOOLS.map((o) => ({ value: o.value, title: tip(tw(o.label), o.key), label: html`<${o.icon} size="md" />` }))} />
    <span class="bd-dock-rule"></span>
    <${ColorBox} label=${t("the pen's colour")} value=${pen.colour} onInput=${(e) => onPen({ colour: e.currentTarget.value })}
      palette=${() => colours} paletteLabel=${t("on this board")} disabled=${pen.tool === "eraser"} />
    <${Segmented} label=${t("width")} value=${pen.size} onChange=${(size) => onPen({ size })} disabled=${pen.tool === "eraser"}
      options=${[[0, t("thin")], [1, t("medium")], [2, t("thick")]].map(([value, title], i) => ({ value, title, label: dot(4 + i * 4) }))} />
    <span class="bd-dock-rule"></span>
    <button type="button" class="bd-tool" title=${t("put the pen down · esc")} onClick=${onDone}>${t("done")}</button>
  </div>`;
}
