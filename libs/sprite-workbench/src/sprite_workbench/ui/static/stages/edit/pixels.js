"use strict";

// The arithmetic on a frame's arrays: a fetched image as raw RGBA, the
// composite of base + mask + paint that gets drawn, the rect bookkeeping a
// stroke needs, and the PNGs the layers leave as. Nothing here knows about
// tools or history; a "frame" is the record store.js builds.

const TINT = [226, 121, 63]; // the brand orange, for the mask preview

export function makeCanvas(width, height) {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  return canvas;
}

// A fetched image as raw RGBA.
export async function imageDataOf(blob) {
  const bitmap = await createImageBitmap(blob);
  const canvas = makeCanvas(bitmap.width, bitmap.height);
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(bitmap, 0, 0);
  bitmap.close();
  return ctx.getImageData(0, 0, canvas.width, canvas.height);
}

export function alphaOf(rgba) {
  const mask = new Uint8ClampedArray(rgba.length / 4);
  for (let i = 0; i < mask.length; i++) mask[i] = rgba[i * 4 + 3];
  return mask;
}

export function hexToRgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

// The frame as it is right now, drawn into `out` over `rect`: base under
// the mask's alpha, the paint over that. With previewMask on, the mask
// itself as a flat tint so the checker shows through what is gone.
export function composite(frame, out, rect, previewMask) {
  const { width, base, mask, paint } = frame;
  const d = out.data;
  for (let y = rect.y; y < rect.y + rect.h; y++) {
    for (let x = rect.x; x < rect.x + rect.w; x++) {
      const i = y * width + x;
      const j = i * 4;
      if (previewMask) {
        d[j] = TINT[0];
        d[j + 1] = TINT[1];
        d[j + 2] = TINT[2];
        d[j + 3] = mask[i];
        continue;
      }
      const ap = paint[j + 3];
      if (ap === 0) {
        d[j] = base[j];
        d[j + 1] = base[j + 1];
        d[j + 2] = base[j + 2];
        d[j + 3] = mask[i];
        continue;
      }
      const sa = ap / 255;
      const ba = (mask[i] / 255) * (1 - sa);
      const oa = sa + ba;
      d[j] = (paint[j] * sa + base[j] * ba) / oa;
      d[j + 1] = (paint[j + 1] * sa + base[j + 1] * ba) / oa;
      d[j + 2] = (paint[j + 2] * sa + base[j + 2] * ba) / oa;
      d[j + 3] = oa * 255;
    }
  }
}

// ---- rects -----------------------------------------------------------------

export function fullRect(frame) {
  return { x: 0, y: 0, w: frame.width, h: frame.height };
}

export function unionRect(a, b) {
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

export function sliceRect(layer, width, rect, channels) {
  const out = new Uint8ClampedArray(rect.w * rect.h * channels);
  for (let row = 0; row < rect.h; row++) {
    const from = ((rect.y + row) * width + rect.x) * channels;
    out.set(layer.subarray(from, from + rect.w * channels), row * rect.w * channels);
  }
  return out;
}

export function writeRect(layer, width, rect, data, channels) {
  for (let row = 0; row < rect.h; row++) {
    const to = ((rect.y + row) * width + rect.x) * channels;
    layer.set(data.subarray(row * rect.w * channels, (row + 1) * rect.w * channels), to);
  }
}

export function isBlank(layer) {
  return !new Uint32Array(layer.buffer).some((v) => v !== 0);
}

// ---- the layers as PNGs ----------------------------------------------------

function layerUrl(frame, fill) {
  const canvas = makeCanvas(frame.width, frame.height);
  const ctx = canvas.getContext("2d");
  const image = ctx.createImageData(frame.width, frame.height);
  fill(image.data);
  ctx.putImageData(image, 0, 0);
  return canvas.toDataURL("image/png");
}

export function maskUrl(frame) {
  return layerUrl(frame, (d) => {
    for (let i = 0; i < frame.mask.length; i++) {
      d[i * 4] = d[i * 4 + 1] = d[i * 4 + 2] = 255;
      d[i * 4 + 3] = frame.mask[i];
    }
  });
}

export function paintUrl(frame) {
  return layerUrl(frame, (d) => d.set(frame.paint));
}

// The colours most of an image is drawn in, most used first, for a colour picker to offer.
// Near colours (the same to 4 bits a channel) count as one, shown as the first of them met;
// see-through pixels count for nothing.
export function topColours(image, count = 10) {
  if (!image) return [];
  const d = image.data;
  const seen = new Map();
  for (let j = 0; j < d.length; j += 4) {
    if (d[j + 3] < 128) continue;
    const key = ((d[j] >> 4) << 8) | ((d[j + 1] >> 4) << 4) | (d[j + 2] >> 4);
    const at = seen.get(key);
    if (at) at.n++;
    else seen.set(key, { n: 1, hex: "#" + [d[j], d[j + 1], d[j + 2]].map((v) => v.toString(16).padStart(2, "0")).join("") });
  }
  return [...seen.values()].sort((a, b) => b.n - a.n).slice(0, count).map((c) => c.hex);
}

// sRGB 0-255 to CIE Lab (D65), so a distance follows what the eye tells apart.
export function lab(r, g, b) {
  const lin = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
  const [lr, lg, lb] = [lin(r), lin(g), lin(b)];
  const f = (t) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);
  const x = f((0.4124 * lr + 0.3576 * lg + 0.1805 * lb) / 0.95047);
  const y = f(0.2126 * lr + 0.7152 * lg + 0.0722 * lb);
  const z = f((0.0193 * lr + 0.1192 * lg + 0.9505 * lb) / 1.08883);
  return [116 * y - 16, 500 * (x - y), 200 * (y - z)];
}

const hexOf = (r, g, b) => "#" + [r, g, b].map((v) => Math.round(v).toString(16).padStart(2, "0")).join("");

// The shades in the `size` x `size` window around a pixel that are within `close` (a Lab distance,
// about a percent of the lightness range) of the pixel's own, for the picker to offer. Every distinct
// colour is a shade, lightest first, with how many pixels of the window wear it; see-through pixels
// count for nothing. Null where the pixel is clear or off the image.
export function nearbyShades(image, x, y, size, close) {
  if (!image || x < 0 || y < 0 || x >= image.width || y >= image.height) return null;
  const { width, height, data: d } = image;
  const at = (y * width + x) * 4;
  if (d[at + 3] < 128) return null;
  const here = lab(d[at], d[at + 1], d[at + 2]);
  const reach = size >> 1;
  const seen = new Map();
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
  const shades = [...seen.values()].filter((s) => s.far <= close).sort((a, b) => b.l - a.l);
  return { under: hexOf(d[at], d[at + 1], d[at + 2]), shades };
}

// A 64px tile of the frame as it is now, for the filmstrip.
export function thumbOf(frame) {
  const full = makeCanvas(frame.width, frame.height);
  const ctx = full.getContext("2d");
  const image = ctx.createImageData(frame.width, frame.height);
  composite(frame, image, fullRect(frame), false);
  ctx.putImageData(image, 0, 0);
  const tile = makeCanvas(64, 64);
  const scale = Math.min(64 / frame.width, 64 / frame.height);
  const w = Math.max(1, Math.round(frame.width * scale));
  const h = Math.max(1, Math.round(frame.height * scale));
  const tctx = tile.getContext("2d");
  tctx.imageSmoothingEnabled = scale < 1;
  tctx.drawImage(full, Math.floor((64 - w) / 2), Math.floor((64 - h) / 2), w, h);
  return tile.toDataURL("image/png");
}
