// The arithmetic on a frame's arrays: a fetched image as raw RGBA, the rect
// bookkeeping a stroke needs, colours. Nothing here knows about tools or
// history; a frame's layers and how they composite are model/layers.ts's.

import { hexOf } from "../../../shared/colour_math.js";
import { composite } from "./model/layers.js";
import type { Frame, Pixels, Rect } from "./model/types.js";

// A shade near the pixel the picker points at: its colour, how many pixels wear it, its lightness
// and how far it is from the pixel's own (Lab).
export type Shade = { n: number; hex: string; l: number; far: number };
export type NearbyShades = { under: string; shades: Shade[] };

export function makeCanvas(width: number, height: number): HTMLCanvasElement {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  return canvas;
}

// A fetched image as raw RGBA.
export async function imageDataOf(blob: Blob): Promise<ImageData> {
  const bitmap = await createImageBitmap(blob);
  const canvas = makeCanvas(bitmap.width, bitmap.height);
  const ctx = canvas.getContext("2d", { willReadFrequently: true })!; // a fresh canvas always has one
  ctx.drawImage(bitmap, 0, 0);
  bitmap.close();
  return ctx.getImageData(0, 0, canvas.width, canvas.height);
}

export function alphaOf(rgba: Pixels): Pixels {
  const mask = new Uint8ClampedArray(rgba.length / 4);
  for (let i = 0; i < mask.length; i++) mask[i] = rgba[i * 4 + 3];
  return mask;
}

export { hexToRgb } from "../../../shared/colour_math.js";

// ---- rects -----------------------------------------------------------------

export function fullRect(frame: Pick<Frame, "width" | "height">): Rect {
  return { x: 0, y: 0, w: frame.width, h: frame.height };
}

export function unionRect(a: Rect | null, b: Rect): Rect {
  if (!a) return { ...b };
  const x = Math.min(a.x, b.x);
  const y = Math.min(a.y, b.y);
  return {
    x,
    y,
    w: Math.max(a.x + a.w, b.x + b.w) - x,
    h: Math.max(a.y + a.h, b.y + b.h) - y,
  };
}

export function sliceRect(layer: Pixels, width: number, rect: Rect, channels: number): Pixels {
  const out = new Uint8ClampedArray(rect.w * rect.h * channels);
  for (let row = 0; row < rect.h; row++) {
    const from = ((rect.y + row) * width + rect.x) * channels;
    out.set(layer.subarray(from, from + rect.w * channels), row * rect.w * channels);
  }
  return out;
}

export function writeRect(layer: Pixels, width: number, rect: Rect, data: Pixels, channels: number): void {
  for (let row = 0; row < rect.h; row++) {
    const to = ((rect.y + row) * width + rect.x) * channels;
    layer.set(data.subarray(row * rect.w * channels, (row + 1) * rect.w * channels), to);
  }
}

export function isBlank(layer: Pixels): boolean {
  return !new Uint32Array(layer.buffer).some((v) => v !== 0);
}

// The colours most of an image is drawn in, most used first, for a colour picker to offer.
// Near colours (the same to 4 bits a channel) count as one, shown as the first of them met;
// see-through pixels count for nothing.
export function topColours(image: ImageData | null, count = 10): string[] {
  if (!image) return [];
  const d = image.data;
  const seen = new Map<number, { n: number; hex: string }>();
  for (let j = 0; j < d.length; j += 4) {
    if (d[j + 3] < 128) continue;
    const key = ((d[j] >> 4) << 8) | ((d[j + 1] >> 4) << 4) | (d[j + 2] >> 4);
    const at = seen.get(key);
    if (at) at.n++;
    else seen.set(key, { n: 1, hex: hexOf(d[j], d[j + 1], d[j + 2]) });
  }
  return [...seen.values()].sort((a, b) => b.n - a.n).slice(0, count).map((c) => c.hex);
}

// sRGB 0-255 to CIE Lab (D65), so a distance follows what the eye tells apart.
export function lab(r: number, g: number, b: number): [number, number, number] {
  const lin = (v: number) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
  const [lr, lg, lb] = [lin(r), lin(g), lin(b)];
  const f = (t: number) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);
  const x = f((0.4124 * lr + 0.3576 * lg + 0.1805 * lb) / 0.95047);
  const y = f(0.2126 * lr + 0.7152 * lg + 0.0722 * lb);
  const z = f((0.0193 * lr + 0.1192 * lg + 0.9505 * lb) / 1.08883);
  return [116 * y - 16, 500 * (x - y), 200 * (y - z)];
}

// Every distinct colour of the `size` x `size` window round (x, y), with how far each is from `here`.
function windowShades(image: ImageData, x: number, y: number, size: number, here: number[]): Map<number, Shade> {
  const { width, height, data: d } = image;
  const reach = size >> 1;
  const seen = new Map<number, Shade>();
  for (let yy = Math.max(0, y - reach); yy <= Math.min(height - 1, y + reach); yy++) {
    for (let xx = Math.max(0, x - reach); xx <= Math.min(width - 1, x + reach); xx++) {
      const j = (yy * width + xx) * 4;
      if (d[j + 3] < 128) continue;
      const key = (d[j] << 16) | (d[j + 1] << 8) | d[j + 2];
      const shade = seen.get(key);
      if (shade) { shade.n++; continue; }
      const l = lab(d[j], d[j + 1], d[j + 2]);
      const far = Math.hypot(l[0] - here[0], l[1] - here[1], l[2] - here[2]);
      seen.set(key, { n: 1, hex: hexOf(d[j], d[j + 1], d[j + 2]), l: l[0], far });
    }
  }
  return seen;
}

// The shades in the `size` x `size` window around a pixel that are within `close` (a Lab distance,
// about a percent of the lightness range) of the pixel's own, for the picker to offer. Every distinct
// colour is a shade, lightest first, with how many pixels of the window wear it; see-through pixels
// count for nothing. Null where the pixel is clear or off the image.
export function nearbyShades(image: ImageData | null, x: number, y: number, size: number, close: number): NearbyShades | null {
  if (!image || x < 0 || y < 0 || x >= image.width || y >= image.height) return null;
  const d = image.data;
  const at = (y * image.width + x) * 4;
  if (d[at + 3] < 128) return null;
  const here = lab(d[at], d[at + 1], d[at + 2]);
  const seen = windowShades(image, x, y, size, here);
  const shades = [...seen.values()].filter((s) => s.far <= close).sort((a, b) => b.l - a.l);
  return { under: hexOf(d[at], d[at + 1], d[at + 2]), shades };
}

// The frame as it is now, on a canvas of its size.
export function canvasOf(frame: Frame): HTMLCanvasElement {
  const canvas = makeCanvas(frame.width, frame.height);
  const ctx = canvas.getContext("2d")!; // a fresh canvas always has one
  const image = ctx.createImageData(frame.width, frame.height);
  composite(frame, image, fullRect(frame));
  ctx.putImageData(image, 0, 0);
  return canvas;
}

// A picture of the frame as it is now, at most `width` wide, for a dialog to show.
export function pictureOf(frame: Frame, width: number): string {
  const scale = Math.min(1, width / frame.width);
  const small = makeCanvas(Math.max(1, Math.round(frame.width * scale)), Math.max(1, Math.round(frame.height * scale)));
  small.getContext("2d")!.drawImage(canvasOf(frame), 0, 0, small.width, small.height); // a fresh canvas always has one
  return small.toDataURL("image/png");
}

// The side of the square a frame's own thumb is drawn in.
const THUMB_SIDE = 64;

// A small tile of the frame as it is now, for the filmstrip.
export function thumbOf(frame: Frame): string {
  const tile = makeCanvas(THUMB_SIDE, THUMB_SIDE);
  const scale = Math.min(THUMB_SIDE / frame.width, THUMB_SIDE / frame.height);
  const w = Math.max(1, Math.round(frame.width * scale));
  const h = Math.max(1, Math.round(frame.height * scale));
  const tctx = tile.getContext("2d")!; // a fresh canvas always has one
  tctx.imageSmoothingEnabled = scale < 1;
  tctx.drawImage(canvasOf(frame), Math.floor((THUMB_SIDE - w) / 2), Math.floor((THUMB_SIDE - h) / 2), w, h);
  return tile.toDataURL("image/png");
}
