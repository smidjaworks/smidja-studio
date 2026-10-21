"use strict";

// The tools of the edit workspace and their arithmetic: what each one is
// called and keyed, the round stamp the brushes lay down, what each brush
// does to a pixel it covers, and the magic eraser's flood fill.

import { IconAnchor, IconBrush, IconEraser, IconHand, IconPalette, IconWand } from "../../icons.js";
import { hexToRgb, unionRect } from "./pixels.js";

export const TOOLS = [
  { id: "hand", label: "hand", Icon: IconHand, key: "h",
    hint: "drag to pan · scroll to zoom · hold space or the middle button with any tool" },
  { id: "restore", label: "restore brush", Icon: IconBrush, key: "b",
    hint: "paint to bring back the original pixels · [ ] resize" },
  { id: "eraser", label: "eraser", Icon: IconEraser, key: "e",
    hint: "paint to erase · [ ] resize · alt restores" },
  { id: "colour", label: "colour brush", Icon: IconPalette, key: "c",
    hint: "paint a colour · [ ] resize" },
  { id: "wand", label: "magic eraser", Icon: IconWand, key: "w",
    hint: "click a colour region to erase it" },
  { id: "anchors", label: "anchors", Icon: IconAnchor, key: "a",
    hint: "click or drag to place · arrows nudge · ctrl+d copies the previous frame's marks" },
];
export const BRUSH_LIKE = new Set(["restore", "eraser", "colour"]);
export const STROKE_LABEL = { restore: "restore brush", eraser: "eraser stroke", colour: "colour brush" };

// The tool record for an id; the eraser when the id is unknown.
export function toolById(id) {
  return TOOLS.find((t) => t.id === id) || TOOLS[2];
}

// One round stamp of coverage 0..1 per pixel, then `apply(i, j, c)` for
// each pixel it covers -- i the pixel, j its RGBA offset. Returns the rect
// it touched, or null.
export function stamp(frame, cx, cy, radius, hardness, strength, apply) {
  const { width, height } = frame;
  const x0 = Math.max(0, Math.floor(cx - radius));
  const x1 = Math.min(width - 1, Math.ceil(cx + radius));
  const y0 = Math.max(0, Math.floor(cy - radius));
  const y1 = Math.min(height - 1, Math.ceil(cy + radius));
  let rect = null;
  for (let y = y0; y <= y1; y++) {
    for (let x = x0; x <= x1; x++) {
      const d = Math.hypot(x + 0.5 - cx, y + 0.5 - cy) / radius;
      if (d > 1) continue;
      let c = hardness >= 1 || d <= hardness ? 1 : 1 - (d - hardness) / (1 - hardness);
      c *= strength;
      if (c <= 0) continue;
      const i = y * width + x;
      apply(i, i * 4, c);
      rect = unionRect(rect, { x, y, w: 1, h: 1 });
    }
  }
  return rect;
}

function eraseAt(frame) {
  return (i, j, c) => {
    frame.mask[i] = frame.mask[i] * (1 - c);
  };
}

function restoreAt(frame) {
  return (i, j, c) => {
    frame.mask[i] = frame.mask[i] + (frame.orig[j + 3] - frame.mask[i]) * c;
  };
}

function paintAt(frame, rgb) {
  const paint = frame.paint;
  return (i, j, c) => {
    const ap = paint[j + 3] / 255;
    const oa = c + ap * (1 - c);
    for (let k = 0; k < 3; k++) {
      paint[j + k] = (rgb[k] * c + paint[j + k] * ap * (1 - c)) / oa;
    }
    paint[j + 3] = oa * 255;
  };
}

// What a brush-like tool does to each pixel a stamp covers on `frame`.
export function brushFor(frame, tool, colour) {
  if (tool === "eraser") return eraseAt(frame);
  if (tool === "restore") return restoreAt(frame);
  return paintAt(frame, hexToRgb(colour));
}

// The magic eraser: every pixel of the base within tolerance of the one
// clicked -- flood-filled from it, or anywhere in the frame -- loses its
// alpha. Returns the rect it changed, or null.
export function wand(frame, px, py, tolerance, contiguous) {
  const { width, height, base, mask } = frame;
  const start = py * width + px;
  if (mask[start] === 0) return null;
  const limit = tolerance * 2.55;
  const r0 = base[start * 4];
  const g0 = base[start * 4 + 1];
  const b0 = base[start * 4 + 2];
  const matches = (i) =>
    mask[i] > 0 &&
    Math.abs(base[i * 4] - r0) <= limit &&
    Math.abs(base[i * 4 + 1] - g0) <= limit &&
    Math.abs(base[i * 4 + 2] - b0) <= limit;
  let rect = null;
  const take = (i) => {
    mask[i] = 0;
    rect = unionRect(rect, { x: i % width, y: Math.floor(i / width), w: 1, h: 1 });
  };
  if (!contiguous) {
    for (let i = 0; i < mask.length; i++) if (matches(i)) take(i);
    return rect;
  }
  const seen = new Uint8Array(mask.length);
  const stack = [start];
  seen[start] = 1;
  while (stack.length) {
    const i = stack.pop();
    if (!matches(i)) continue;
    take(i);
    const x = i % width;
    const y = (i - x) / width;
    if (x > 0 && !seen[i - 1]) { seen[i - 1] = 1; stack.push(i - 1); }
    if (x < width - 1 && !seen[i + 1]) { seen[i + 1] = 1; stack.push(i + 1); }
    if (y > 0 && !seen[i - width]) { seen[i - width] = 1; stack.push(i - width); }
    if (y < height - 1 && !seen[i + width]) { seen[i + width] = 1; stack.push(i + width); }
  }
  return rect;
}
