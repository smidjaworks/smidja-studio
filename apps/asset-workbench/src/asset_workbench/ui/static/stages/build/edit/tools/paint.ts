// The arithmetic the tools share: the round stamp the brushes lay down, what
// each brush does to a pixel it covers, the pencil's square and line, and the
// selection that cuts them. No state and no DOM; the tools beside this file
// call it (the magic wand's region is select.ts's).

import { hexToRgb, unionRect } from "../pixels.js";
import type { Role, RoleLayers } from "../model/layers.js";
import type { PixelApply } from "../model/session.js";
import type { Frame, Point, Rect } from "../model/types.js";

// `apply` cut to the frame's selection (select.ts) when it has one: while there is a selection a
// tool paints inside it only, as in Photoshop.
export function inside(frame: Frame, apply: PixelApply): PixelApply {
  const selection = frame.selection;
  if (!selection) return apply;
  return (i, j, c) => {
    if (selection[i]) apply(i, j, c);
  };
}

// One round stamp of coverage 0..1 per pixel, then `apply(i, j, c)` for
// each pixel it covers -- i the pixel, j its RGBA offset. Returns the rect
// it touched, or null.
export function stamp(
  frame: Frame, cx: number, cy: number, radius: number, hardness: number, strength: number, apply: PixelApply,
): Rect | null {
  const { width, height } = frame;
  const x0 = Math.max(0, Math.floor(cx - radius));
  const x1 = Math.min(width - 1, Math.ceil(cx + radius));
  const y0 = Math.max(0, Math.floor(cy - radius));
  const y1 = Math.min(height - 1, Math.ceil(cy + radius));
  let rect: Rect | null = null;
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

// `layers` is a session target's role layers (model/session.ts): `cut`, the mask of what stays,
// `paint` and `paints`, every pixels layer. The eraser and the restore brush fade every paint
// layer too, or colour-brush pixels would stay on top: what is erased is gone from the frame.
function eraseAt({ cut, paints }: RoleLayers): PixelApply {
  const mask = cut.data;
  const ps = paints.map((layer) => layer.data);
  return (i, j, c) => {
    mask[i] = mask[i] * (1 - c);
    for (const p of ps) p[j + 3] = p[j + 3] * (1 - c);
  };
}

function restoreAt(frame: Frame, { cut, paints }: RoleLayers): PixelApply {
  const mask = cut.data;
  const ps = paints.map((layer) => layer.data);
  return (i, j, c) => {
    mask[i] = mask[i] + (frame.orig[j + 3] - mask[i]) * c;
    for (const p of ps) p[j + 3] = p[j + 3] * (1 - c);
  };
}

function paintAt({ paint: layer }: RoleLayers, rgb: number[]): PixelApply {
  const paint = layer.data;
  return (i, j, c) => {
    const ap = paint[j + 3] / 255;
    const oa = c + ap * (1 - c);
    for (let k = 0; k < 3; k++) {
      paint[j + k] = (rgb[k] * c + paint[j + k] * ap * (1 - c)) / oa;
    }
    paint[j + 3] = oa * 255;
  };
}

// The roles each brush action changes (model/layers.ts ROLES).
export const BRUSH_ROLES: Record<string, Role[]> = { erase: ["cut", "paints"], restore: ["cut", "paints"], paint: ["paint"] };

// What a brush does to each pixel a stamp covers on `frame`'s role `layers`: "erase",
// "restore" or "paint" (in `colour`).
export function brushFor(frame: Frame, layers: RoleLayers, action: string | undefined, colour: string): PixelApply {
  if (action === "erase") return eraseAt(layers);
  if (action === "restore") return restoreAt(frame, layers);
  return paintAt(layers, hexToRgb(colour));
}

// The pencil: a pixel is the colour, whole, or it is gone (the cut and every paint layer), never a blend.
export function pencilFor({ cut, paint, paints }: RoleLayers, colour: string, erase: boolean): PixelApply {
  const rgb = hexToRgb(colour);
  const mask = cut.data;
  const p = paint.data;
  return (i, j) => {
    if (erase) {
      mask[i] = 0;
      for (const layer of paints) layer.data[j + 3] = 0;
      return;
    }
    p[j] = rgb[0];
    p[j + 1] = rgb[1];
    p[j + 2] = rgb[2];
    p[j + 3] = 255;
  };
}

// A square of `size` pixels with (x, y) at its middle (its upper left when `size` is even), cut
// to the frame; `apply(i, j)` for each pixel (whole: the pencil reads no coverage). Returns the
// rect it touched, or null.
export function dab(frame: Frame, x: number, y: number, size: number, apply: PixelApply): Rect | null {
  const x0 = Math.max(0, x - ((size - 1) >> 1));
  const y0 = Math.max(0, y - ((size - 1) >> 1));
  const x1 = Math.min(frame.width - 1, x - ((size - 1) >> 1) + size - 1);
  const y1 = Math.min(frame.height - 1, y - ((size - 1) >> 1) + size - 1);
  if (x1 < x0 || y1 < y0) return null;
  for (let py = y0; py <= y1; py++) {
    for (let px = x0; px <= x1; px++) {
      const i = py * frame.width + px;
      apply(i, i * 4, 1);
    }
  }
  return { x: x0, y: y0, w: x1 - x0 + 1, h: y1 - y0 + 1 };
}

// Every pixel on the straight line from `a` to `b`, ends included, so a fast drag leaves no gap.
export function line(a: Point, b: Point, visit: (x: number, y: number) => void): void {
  let { x, y } = a;
  const dx = Math.abs(b.x - x);
  const dy = -Math.abs(b.y - y);
  const sx = x < b.x ? 1 : -1;
  const sy = y < b.y ? 1 : -1;
  let err = dx + dy;
  for (;;) {
    visit(x, y);
    if (x === b.x && y === b.y) return;
    const e2 = 2 * err;
    if (e2 >= dy) {
      err += dy;
      x += sx;
    }
    if (e2 <= dx) {
      err += dx;
      y += sy;
    }
  }
}
