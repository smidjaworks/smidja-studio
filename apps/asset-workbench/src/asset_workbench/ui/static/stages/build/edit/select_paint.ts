// What is done to the selected pixels (select.ts holds which they are): erase them, fill them,
// shade them darker or lighter, or recolour them. Each action writes the frame's role layers
// `layers` ({ cut, paint, paints }, model/session.ts).

import { shown } from "./select.js";
import type { RoleLayers } from "./model/layers.js";
import type { Frame } from "./model/types.js";

type Rgb = [number, number, number] | number[];

// A new colour for each selected pixel, written as the frame shows it: into the paint layer at the
// pixel's own alpha, the cut cleared under a pixel that is not whole so the alpha stays what it was.
// `recolour(r, g, b)` returns the new [r, g, b]; see-through pixels are left alone unless `fill`.
function paintSelected(
  frame: Frame, { cut, paint: layer }: RoleLayers, selection: Uint8Array,
  recolour: (r: number, g: number, b: number) => Rgb, fill = false,
): void {
  const px = shown(frame);
  const paint = layer.data;
  const mask = cut.data;
  for (let i = 0; i < selection.length; i++) {
    if (!selection[i]) continue;
    const j = i * 4;
    const a = fill ? 255 : px[j + 3];
    if (!a) continue;
    const [r, g, b] = recolour(px[j], px[j + 1], px[j + 2]);
    paint[j] = r;
    paint[j + 1] = g;
    paint[j + 2] = b;
    paint[j + 3] = a;
    if (a < 255) mask[i] = 0;
  }
}

// Every selected pixel gone: cut and paint both, as the pencil erases.
export function eraseSelected(frame: Frame, { cut, paints }: Pick<RoleLayers, "cut" | "paints">, selection: Uint8Array): void {
  for (let i = 0; i < selection.length; i++) {
    if (!selection[i]) continue;
    cut.data[i] = 0;
    for (const layer of paints) layer.data[i * 4 + 3] = 0;
  }
}

// Every selected pixel the colour `rgb`, whole; the outside ring is filled too, so a new outline can be drawn.
export function fillSelected(frame: Frame, layers: RoleLayers, selection: Uint8Array, rgb: Rgb): void {
  paintSelected(frame, layers, selection, () => rgb, true);
}

// Each selected pixel `amount` (0..1) of the way to black (negative) or to white (positive).
export function shadeSelected(frame: Frame, layers: RoleLayers, selection: Uint8Array, amount: number): void {
  const to = amount < 0 ? 0 : 255;
  const share = Math.abs(amount);
  paintSelected(frame, layers, selection, (r, g, b) => [r + (to - r) * share, g + (to - g) * share, b + (to - b) * share].map(Math.round));
}

// Each selected pixel in the hue and saturation of `rgb`, keeping its own lightness.
export function recolourSelected(frame: Frame, layers: RoleLayers, selection: Uint8Array, rgb: Rgb): void {
  const [h, s] = hsl(rgb[0], rgb[1], rgb[2]);
  paintSelected(frame, layers, selection, (r, g, b) => rgbOf(h, s, hsl(r, g, b)[2]));
}

function hsl(r: number, g: number, b: number): [number, number, number] {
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

function rgbOf(h: number, s: number, l: number): number[] {
  if (!s) return [l, l, l].map((v) => Math.round(v * 255));
  const q = l < 0.5 ? l * (1 + s) : l + s - l * s;
  const p = 2 * l - q;
  const channel = (t: number) => {
    if (t < 0) t += 1;
    if (t > 1) t -= 1;
    if (t < 1 / 6) return p + (q - p) * 6 * t;
    if (t < 1 / 2) return q;
    if (t < 2 / 3) return p + (q - p) * (2 / 3 - t) * 6;
    return p;
  };
  return [channel(h + 1 / 3), channel(h), channel(h - 1 / 3)].map((v) => Math.round(v * 255));
}
