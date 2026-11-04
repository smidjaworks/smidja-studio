// A mask: which pixels of a frame something applies to, one byte a pixel (1 in, 0 out), as a
// Uint8Array the frame's width x height. The selection is one; a tool painting while it is held
// paints through it. Pure functions, no DOM.

import type { Rect } from "./types.js";

// How a pick lands on the selection there is.
export type How = "replace" | "add" | "take";

// `picked` laid onto `old` (either may be null): "replace", "add" or "take". Null when nothing is left.
export function combine(old: Uint8Array | null | undefined, picked: Uint8Array, how: How = "replace"): Uint8Array | null {
  if (how === "replace" || !old) return how === "take" ? null : picked;
  const out = old.slice();
  for (let i = 0; i < out.length; i++) {
    if (how === "add") out[i] = out[i] | picked[i];
    else if (picked[i]) out[i] = 0;
  }
  return countOf(out) ? out : null;
}

// The selection moved by (dx, dy) pixels; what moves off the frame is dropped.
export function shift(selection: Uint8Array, width: number, height: number, dx: number, dy: number): Uint8Array {
  const out = new Uint8Array(selection.length);
  for (let y = 0; y < height; y++) {
    const ty = y + dy;
    if (ty < 0 || ty >= height) continue;
    for (let x = 0; x < width; x++) {
      const tx = x + dx;
      if (tx >= 0 && tx < width && selection[y * width + x]) out[ty * width + tx] = 1;
    }
  }
  return out;
}

// The edge between selected and unselected pixels as one SVG path in frame pixels, for the marching
// ants: horizontal edges first, then vertical, a run along one row or column drawn as one segment.
export function antsPath(selection: Uint8Array, width: number, height: number): string {
  const at = (x: number, y: number) => x >= 0 && y >= 0 && x < width && y < height && selection[y * width + x] === 1;
  const parts: string[] = [];
  for (let y = 0; y <= height; y++) {
    let run = -1;
    for (let x = 0; x <= width; x++) {
      const edge = x < width && at(x, y) !== at(x, y - 1);
      if (edge && run < 0) run = x;
      if (!edge && run >= 0) {
        parts.push(`M${run} ${y}H${x}`);
        run = -1;
      }
    }
  }
  for (let x = 0; x <= width; x++) {
    let run = -1;
    for (let y = 0; y <= height; y++) {
      const edge = y < height && at(x, y) !== at(x - 1, y);
      if (edge && run < 0) run = y;
      if (!edge && run >= 0) {
        parts.push(`M${x} ${run}V${y}`);
        run = -1;
      }
    }
  }
  return parts.join("");
}

export function countOf(selection: Uint8Array | null | undefined): number {
  let n = 0;
  if (selection) for (let i = 0; i < selection.length; i++) n += selection[i];
  return n;
}

// The bounding rect of the selection, or null when it is empty.
export function rectOf(selection: Uint8Array, width: number): Rect | null {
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
