"use strict";

// The selection: which pixels of a frame the selection section's actions (and, when asked,
// the tools) work on. Pure functions over a frame record (store.js) and a Uint8Array of 0/1
// per pixel; the panel and index.js hold none of the arithmetic.
//
// A rule picks the pixels from the frame as it shows now (base, mask and paint composited):
//   band      the opaque pixels within `width` steps of see-through (4-neighbour), the edge
//   mismatch  the band pixels unlike every pixel one step further in (a Lab distance over
//             `tolerance`): a fringe or a halo left by the key. With `keepOutline` the band's
//             commonest colour is never taken, as a drawn outline is always unlike the fill
//   outside   the see-through pixels within `width` steps of the sprite, to draw an outline in
// The edge of the image is see-through for a band and nothing for the outside ring.

import { composite, fullRect, lab } from "./pixels.js";

// The rules, as the selection section's pills offer them.
export const MODES = [
  { value: "band", label: "band", title: "the sprite's edge: opaque pixels this many steps from see-through" },
  { value: "mismatch", label: "mismatch", title: "edge pixels unlike the pixel further in: a fringe or halo the key left" },
  { value: "outside", label: "outside", title: "see-through pixels around the sprite, to draw an outline in" },
];

// The frame's pixels as they show, RGBA.
export function shown(frame) {
  const out = { data: new Uint8ClampedArray(frame.width * frame.height * 4) };
  composite(frame, out, fullRect(frame), false);
  return out.data;
}

// Steps to the nearest pixel that is not `inside` (4-neighbour), 0 where not inside. With
// `border`, off the image counts as not inside.
export function distances(width, height, inside, border) {
  const d = new Uint16Array(width * height);
  const queue = new Int32Array(width * height);
  let head = 0;
  let tail = 0;
  const outsideAt = (x, y) => (x < 0 || y < 0 || x >= width || y >= height ? border : !inside[y * width + x]);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const i = y * width + x;
      if (!inside[i]) continue;
      if (outsideAt(x - 1, y) || outsideAt(x + 1, y) || outsideAt(x, y - 1) || outsideAt(x, y + 1)) {
        d[i] = 1;
        queue[tail++] = i;
      }
    }
  }
  while (head < tail) {
    const i = queue[head++];
    const x = i % width;
    const y = (i - x) / width;
    for (const [a, b] of [[x - 1, y], [x + 1, y], [x, y - 1], [x, y + 1]]) {
      if (a < 0 || b < 0 || a >= width || b >= height) continue;
      const j = b * width + a;
      if (inside[j] && !d[j]) {
        d[j] = d[i] + 1;
        queue[tail++] = j;
      }
    }
  }
  return d;
}

const keyOf = (px, j) => (px[j] << 16) | (px[j + 1] << 8) | px[j + 2];

// The commonest colour of the band, as a key (r << 16 | g << 8 | b); -1 when the band is empty.
function commonest(px, picked) {
  const counts = new Map();
  let best = -1;
  let most = 0;
  for (let i = 0; i < picked.length; i++) {
    if (!picked[i]) continue;
    const k = keyOf(px, i * 4);
    const n = (counts.get(k) || 0) + 1;
    counts.set(k, n);
    if (n > most) {
      most = n;
      best = k;
    }
  }
  return best;
}

const labAt = (px, i) => lab(px[i * 4], px[i * 4 + 1], px[i * 4 + 2]);
const far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);

// The pixels `rule` picks on `frame`: { selection, count, outline } where `outline` is the hex
// of the colour mismatch kept out (or null).
export function selectBy(frame, rule) {
  const { width, height } = frame;
  const px = shown(frame);
  const opaque = new Uint8Array(width * height);
  for (let i = 0; i < opaque.length; i++) opaque[i] = px[i * 4 + 3] > 0 ? 1 : 0;
  const w = Math.max(1, Math.round(rule.width));
  const selection = new Uint8Array(width * height);
  let outline = null;
  if (rule.mode === "outside") {
    const clear = opaque.map((v) => 1 - v);
    const d = distances(width, height, clear, false);
    for (let i = 0; i < d.length; i++) if (d[i] && d[i] <= w) selection[i] = 1;
  } else {
    const d = distances(width, height, opaque, true);
    for (let i = 0; i < d.length; i++) if (d[i] && d[i] <= w) selection[i] = 1;
    if (rule.mode === "mismatch") {
      const band = selection.slice();
      selection.fill(0);
      const kept = rule.keepOutline ? commonest(px, band) : -1;
      if (kept >= 0) outline = "#" + kept.toString(16).padStart(6, "0");
      const keptLab = kept >= 0 ? lab(kept >> 16, (kept >> 8) & 255, kept & 255) : null;
      for (let i = 0; i < band.length; i++) {
        if (!band[i]) continue;
        const here = labAt(px, i);
        if (keptLab && far(here, keptLab) <= rule.tolerance) continue;
        const x = i % width;
        const y = (i - x) / width;
        let inner = 0;
        let unlike = 0;
        for (const [a, b] of [[x - 1, y], [x + 1, y], [x, y - 1], [x, y + 1]]) {
          if (a < 0 || b < 0 || a >= width || b >= height) continue;
          const j = b * width + a;
          if (d[j] !== d[i] + 1) continue;
          inner++;
          if (far(here, labAt(px, j)) > rule.tolerance) unlike++;
        }
        if (inner && unlike === inner) selection[i] = 1;
      }
    }
  }
  if (rule.invert) for (let i = 0; i < selection.length; i++) selection[i] = 1 - selection[i];
  return { selection, count: countOf(selection), outline };
}

export function countOf(selection) {
  let n = 0;
  if (selection) for (let i = 0; i < selection.length; i++) n += selection[i];
  return n;
}

// The bounding rect of the selection, or null when it is empty.
export function rectOf(selection, width) {
  let x0 = Infinity;
  let y0 = Infinity;
  let x1 = -1;
  let y1 = -1;
  for (let i = 0; i < selection.length; i++) {
    if (!selection[i]) continue;
    const x = i % width;
    const y = (i - x) / width;
    if (x < x0) x0 = x;
    if (x > x1) x1 = x;
    if (y < y0) y0 = y;
    if (y > y1) y1 = y;
  }
  return x1 < 0 ? null : { x: x0, y: y0, w: x1 - x0 + 1, h: y1 - y0 + 1 };
}

// ---- what is done to the selected pixels -------------------------------------

// A new colour for each selected pixel, written as the frame shows it: into the paint layer at the
// pixel's own alpha, the mask cleared under a pixel that is not whole so the alpha stays what it was.
// `recolour(r, g, b)` returns the new [r, g, b]; see-through pixels are left alone unless `fill`.
function paintSelected(frame, selection, recolour, fill = false) {
  const px = shown(frame);
  for (let i = 0; i < selection.length; i++) {
    if (!selection[i]) continue;
    const j = i * 4;
    const a = fill ? 255 : px[j + 3];
    if (!a) continue;
    const [r, g, b] = recolour(px[j], px[j + 1], px[j + 2]);
    frame.paint[j] = r;
    frame.paint[j + 1] = g;
    frame.paint[j + 2] = b;
    frame.paint[j + 3] = a;
    if (a < 255) frame.mask[i] = 0;
  }
}

// Every selected pixel gone: mask and paint both, as the pencil erases.
export function eraseSelected(frame, selection) {
  for (let i = 0; i < selection.length; i++) {
    if (!selection[i]) continue;
    frame.mask[i] = 0;
    frame.paint[i * 4 + 3] = 0;
  }
}

// Every selected pixel the colour `rgb`, whole; the outside ring is filled too, so a new outline can be drawn.
export function fillSelected(frame, selection, rgb) {
  paintSelected(frame, selection, () => rgb, true);
}

// Each selected pixel `amount` (0..1) of the way to black (negative) or to white (positive).
export function shadeSelected(frame, selection, amount) {
  const to = amount < 0 ? 0 : 255;
  const t = Math.abs(amount);
  paintSelected(frame, selection, (r, g, b) => [r + (to - r) * t, g + (to - g) * t, b + (to - b) * t].map(Math.round));
}

// Each selected pixel in the hue and saturation of `rgb`, keeping its own lightness.
export function recolourSelected(frame, selection, rgb) {
  const [h, s] = hsl(...rgb);
  paintSelected(frame, selection, (r, g, b) => rgbOf(h, s, hsl(r, g, b)[2]));
}

function hsl(r, g, b) {
  r /= 255;
  g /= 255;
  b /= 255;
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  const l = (max + min) / 2;
  if (max === min) return [0, 0, l];
  const d = max - min;
  const s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
  const h = max === r ? (g - b) / d + (g < b ? 6 : 0) : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return [h / 6, s, l];
}

function rgbOf(h, s, l) {
  if (!s) return [l, l, l].map((v) => Math.round(v * 255));
  const q = l < 0.5 ? l * (1 + s) : l + s - l * s;
  const p = 2 * l - q;
  const channel = (t) => {
    if (t < 0) t += 1;
    if (t > 1) t -= 1;
    if (t < 1 / 6) return p + (q - p) * 6 * t;
    if (t < 1 / 2) return q;
    if (t < 2 / 3) return p + (q - p) * (2 / 3 - t) * 6;
    return p;
  };
  return [channel(h + 1 / 3), channel(h), channel(h - 1 / 3)].map((v) => Math.round(v * 255));
}

// The selection as a tint over the frame, for the overlay canvas: RGBA, the frame's size.
export function tintOf(selection, width, height) {
  const out = new ImageData(width, height);
  for (let i = 0; i < selection.length; i++) {
    if (!selection[i]) continue;
    const j = i * 4;
    out.data[j] = 0;
    out.data[j + 1] = 170;
    out.data[j + 2] = 255;
    out.data[j + 3] = 130;
  }
  return out;
}
