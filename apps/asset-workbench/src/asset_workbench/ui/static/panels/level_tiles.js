"use strict";

// A level's tile layers: a tileset (one of the area's tileset backgrounds, cut into `src` px tiles)
// painted into the cells of the level's grid. Here: a tileset's pixels, a layer drawn onto a canvas,
// the paint tools' arithmetic, the edge check, and the palette the inspector picks tiles from.
//
// A cell is [x, y, tile x, tile y], in tiles. A stamp is the block of the tileset picked in the
// palette ({tx, ty, w, h}); the brush prints it, a box repeats it, a fill repeats it over the run of
// cells that were alike. The edge check compares the pixels two painted neighbours touch with: a step
// there that is much bigger than the steps inside either tile is a seam the eye catches, so it is
// outlined amber on the level and counted in the inspector.

import { useEffect, useMemo, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { clamp } from "../lib/format.js";

// The tools by id; their keys are the level scope's actions of the same ids (level_editor.js).
export const TILE_TOOLS = [["brush", "brush"], ["box", "box"], ["fill", "fill"], ["erase", "erase"]];
export const COLLISIONS = [["solid", "solid"], ["one_way", "one way"], ["none", "none"]];
// How much bigger than the steps inside the two tiles the step across their edge may be.
const SEAM = 28;
const FILL_MAX = 20000;
// The largest side a layer's canvas is drawn at; a bigger level is drawn smaller and stretched.
const CANVAS_MAX = 8192;

const at = (x, y) => `${x},${y}`;
const mod = (n, m) => ((n % m) + m) % m;

export const cellMap = (cells) => new Map(cells.map((c) => [at(c[0], c[1]), c]));
export const cellList = (map) => [...map.values()];

// The tileset's picture and its pixels once loaded, cut into `src` px tiles; null until then.
export function useTileset(image, src) {
  const [loaded, setLoaded] = useState(null);
  useEffect(() => {
    setLoaded(null);
    if (!image) return undefined;
    let live = true;
    const img = new Image();
    img.onload = () => {
      if (!live) return;
      let pixels = null;
      try {
        const c = document.createElement("canvas");
        c.width = img.naturalWidth;
        c.height = img.naturalHeight;
        const g = c.getContext("2d");
        g.drawImage(img, 0, 0);
        pixels = g.getImageData(0, 0, c.width, c.height);
      } catch {
        pixels = null; // the edge check is left out; painting still works
      }
      setLoaded({ img, pixels, w: img.naturalWidth, h: img.naturalHeight });
    };
    img.src = image;
    return () => { live = false; };
  }, [image]);
  return useMemo(() => (loaded && src > 0
    ? { ...loaded, src, columns: Math.max(1, Math.floor(loaded.w / src)), rows: Math.max(1, Math.floor(loaded.h / src)) }
    : null), [loaded, src]);
}

// The mean step between two strips of `len` pixels: (x0, y0) and (x1, y1), each walking (dx, dy).
// Pixels clear in both are skipped; a step in alpha counts like one in colour.
function strip(pixels, x0, y0, x1, y1, dx, dy, len) {
  const { data, width } = pixels;
  let sum = 0;
  let n = 0;
  for (let i = 0; i < len; i++) {
    const p = ((y0 + i * dy) * width + x0 + i * dx) * 4;
    const q = ((y1 + i * dy) * width + x1 + i * dx) * 4;
    if (data[p + 3] < 32 && data[q + 3] < 32) continue;
    const r = data[p] - data[q];
    const g = data[p + 1] - data[q + 1];
    const b = data[p + 2] - data[q + 2];
    sum += Math.sqrt(r * r + g * g + b * b) + Math.abs(data[p + 3] - data[q + 3]);
    n++;
  }
  return n ? sum / n : 0;
}

// Whether tile `a` and tile `b` (b to the right of a, or below it) make a seam.
function seamBetween(set, memo, a, b, right) {
  const id = `${a[0]},${a[1]}${right ? ">" : "v"}${b[0]},${b[1]}`;
  if (memo.has(id)) return memo.get(id);
  const s = set.src;
  const ax = a[0] * s;
  const ay = a[1] * s;
  const bx = b[0] * s;
  const by = b[1] * s;
  let found = false;
  if (s >= 2) {
    const across = right
      ? strip(set.pixels, ax + s - 1, ay, bx, by, 0, 1, s)
      : strip(set.pixels, ax, ay + s - 1, bx, by, 1, 0, s);
    const inside = right
      ? Math.max(strip(set.pixels, ax + s - 2, ay, ax + s - 1, ay, 0, 1, s), strip(set.pixels, bx, by, bx + 1, by, 0, 1, s))
      : Math.max(strip(set.pixels, ax, ay + s - 2, ax, ay + s - 1, 1, 0, s), strip(set.pixels, bx, by, bx, by + 1, 1, 0, s));
    found = across - inside > SEAM;
  }
  memo.set(id, found);
  return found;
}

// The edges between painted neighbours that do not meet: [{x, y, right}] (the edge on the cell's
// right, or else under it). Empty while the tileset's pixels are not known.
export function seams(cells, set) {
  if (!set?.pixels) return [];
  const memo = new Map();
  const map = cellMap(cells);
  const inSet = (c) => c && c[2] < set.columns && c[3] < set.rows;
  const out = [];
  for (const c of cells) {
    if (!inSet(c)) continue;
    const right = map.get(at(c[0] + 1, c[1]));
    if (inSet(right) && seamBetween(set, memo, [c[2], c[3]], [right[2], right[3]], true)) out.push({ x: c[0], y: c[1], right: true });
    const below = map.get(at(c[0], c[1] + 1));
    if (inSet(below) && seamBetween(set, memo, [c[2], c[3]], [below[2], below[3]], false)) out.push({ x: c[0], y: c[1], right: false });
  }
  return out;
}

// ---- the paint tools: each changes a Map of cells in place -----------------------------------------

function put(map, bounds, x, y, tx, ty) {
  if (x < 0 || y < 0 || x >= bounds.columns || y >= bounds.rows) return;
  map.set(at(x, y), [x, y, tx, ty]);
}

// The brush: the stamp printed with its top-left tile on (x, y).
export function stampAt(map, bounds, stamp, x, y) {
  for (let dy = 0; dy < stamp.h; dy++) for (let dx = 0; dx < stamp.w; dx++) put(map, bounds, x + dx, y + dy, stamp.tx + dx, stamp.ty + dy);
}

// The cells a box from (x0, y0) to (x1, y1) covers, the stamp repeated from its first corner.
export function boxOf(map, bounds, stamp, x0, y0, x1, y1) {
  const [left, right] = [Math.min(x0, x1), Math.max(x0, x1)];
  const [top, bottom] = [Math.min(y0, y1), Math.max(y0, y1)];
  for (let y = top; y <= bottom; y++) {
    for (let x = left; x <= right; x++) put(map, bounds, x, y, stamp.tx + mod(x - x0, stamp.w), stamp.ty + mod(y - y0, stamp.h));
  }
}

// A fill from (x, y): every cell joined to it that holds the same tile (or is empty, as it is) takes
// the stamp, repeated from (x, y). At most FILL_MAX cells; answers how many were filled.
export function fillFrom(map, bounds, stamp, x, y) {
  if (x < 0 || y < 0 || x >= bounds.columns || y >= bounds.rows) return 0;
  const tileAt = (cx, cy) => { const c = map.get(at(cx, cy)); return c ? `${c[2]},${c[3]}` : ""; };
  const target = tileAt(x, y);
  const seen = new Set([at(x, y)]);
  const todo = [[x, y]];
  const run = [];
  while (todo.length && run.length < FILL_MAX) {
    const [cx, cy] = todo.pop();
    run.push([cx, cy]);
    for (const [nx, ny] of [[cx + 1, cy], [cx - 1, cy], [cx, cy + 1], [cx, cy - 1]]) {
      const id = at(nx, ny);
      if (nx < 0 || ny < 0 || nx >= bounds.columns || ny >= bounds.rows || seen.has(id) || tileAt(nx, ny) !== target) continue;
      seen.add(id);
      todo.push([nx, ny]);
    }
  }
  for (const [cx, cy] of run) put(map, bounds, cx, cy, stamp.tx + mod(cx - x, stamp.w), stamp.ty + mod(cy - y, stamp.h));
  return run.length;
}

export function eraseAt(map, x, y) {
  map.delete(at(x, y));
}

// The cells a stroke passes from (x0, y0) to (x1, y1), so a quick drag leaves no gaps.
export function cellsBetween(x0, y0, x1, y1) {
  const steps = Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0));
  const out = [];
  for (let i = 1; i <= steps; i++) out.push([Math.round(x0 + ((x1 - x0) * i) / steps), Math.round(y0 + ((y1 - y0) * i) / steps)]);
  return out;
}

// ---- drawing ---------------------------------------------------------------------------------------

// One tile layer drawn on a canvas the level's size, and its seams outlined when `showSeams`.
export function TileLayerCanvas({ layer, level, image, showSeams }) {
  const ref = useRef(null);
  const set = useTileset(image, layer.src);
  const found = useMemo(() => (showSeams ? seams(layer.cells, set) : []), [layer.cells, set, showSeams]);
  const k = Math.min(1, CANVAS_MAX / level.w, CANVAS_MAX / level.h);
  const width = Math.max(1, Math.round(level.w * k));
  const height = Math.max(1, Math.round(level.h * k));
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const g = canvas.getContext("2d");
    g.clearRect(0, 0, width, height);
    if (!set) return;
    g.imageSmoothingEnabled = false;
    const t = level.tile * k;
    for (const [x, y, tx, ty] of layer.cells) {
      if (tx >= set.columns || ty >= set.rows) continue;
      g.drawImage(set.img, tx * set.src, ty * set.src, set.src, set.src, x * t, y * t, t, t);
    }
    if (!found.length) return;
    g.strokeStyle = getComputedStyle(canvas).getPropertyValue("--accent-warn").trim(); // a seam, in the theme's warn
    g.lineWidth = Math.max(1.5, t / 8);
    g.beginPath();
    for (const s of found) {
      if (s.right) { g.moveTo((s.x + 1) * t, s.y * t); g.lineTo((s.x + 1) * t, (s.y + 1) * t); }
      else { g.moveTo(s.x * t, (s.y + 1) * t); g.lineTo((s.x + 1) * t, (s.y + 1) * t); }
    }
    g.stroke();
  }, [layer.cells, set, found, width, height, level.tile, k]);
  return html`<canvas ref=${ref} class="lv-tiles" width=${width} height=${height} aria-hidden="true"
    style=${`width:${level.w}px;height:${level.h}px`}></canvas>`;
}

// The tileset as a grid to pick a stamp from (drag for a block of tiles). With `marking`, a click
// makes a tile solid or not instead. `solid` is [[tx, ty]].
export function TilePalette({ set, stamp, solid, marking, onStamp, onSolid }) {
  const drag = useRef(null);
  if (!set) return html`<p class="hint">Loading the tileset…</p>`;
  const fit = Math.min(4, 248 / set.w);
  const cell = set.src * fit;
  const hard = new Set(solid.map((t) => at(t[0], t[1])));
  const tileOf = (e) => {
    const box = e.currentTarget.getBoundingClientRect();
    return [
      clamp(Math.floor((e.clientX - box.left) / cell), 0, set.columns - 1),
      clamp(Math.floor((e.clientY - box.top) / cell), 0, set.rows - 1),
    ];
  };
  const block = (a, b) => ({ tx: Math.min(a[0], b[0]), ty: Math.min(a[1], b[1]), w: Math.abs(a[0] - b[0]) + 1, h: Math.abs(a[1] - b[1]) + 1 });
  return html`<div class="lv-palette" role="grid" aria-label="tileset"
    style=${`width:${set.columns * cell}px;height:${set.rows * cell}px;background-image:url("${set.img.src}");` +
      `background-size:${set.w * fit}px ${set.h * fit}px;--cell:${cell}px`}
    onPointerDown=${(e) => {
      if (e.button !== 0) return;
      const t = tileOf(e);
      if (marking) { onSolid(t); return; }
      e.currentTarget.setPointerCapture(e.pointerId);
      drag.current = t;
      onStamp(block(t, t));
    }}
    onPointerMove=${(e) => { if (drag.current) onStamp(block(drag.current, tileOf(e))); }}
    onPointerUp=${() => { drag.current = null; }}>
    ${[...hard].map((id) => {
      const [tx, ty] = id.split(",").map(Number);
      return tx < set.columns && ty < set.rows && html`<span key=${id} class="lv-pal-solid" title="solid"
        style=${`left:${tx * cell}px;top:${ty * cell}px;width:${cell}px;height:${cell}px`}></span>`;
    })}
    ${stamp && html`<span class="lv-pal-pick" style=${`left:${stamp.tx * cell}px;top:${stamp.ty * cell}px;` +
      `width:${stamp.w * cell}px;height:${stamp.h * cell}px`}></span>`}
  </div>`;
}
