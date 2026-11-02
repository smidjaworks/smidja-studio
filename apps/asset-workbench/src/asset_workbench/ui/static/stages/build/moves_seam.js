// @ts-check
"use strict";

// How well a clip loops (make moves, M3): its seam is how far its last frame is from its first,
// measured on small copies of the two frames the clip player's strip already serves. A looping
// move whose seam is large will jump each time it starts over; *find the loop in it* looks for the
// later frame closest to the first and ends the move's range there.

import * as api from "../../lib/api.js";

// Past this a looping move is said to jump.
export const SEAM_FLAG = 10;
// The width the frames are compared at: enough to see a pose, little to fetch.
const WIDTH = 32;
// The most frames the loop finder reads.
const LOOKS = 48;

/** @param {string} url @returns {Promise<Uint8ClampedArray>} */
function pixels(url) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => {
      const canvas = document.createElement("canvas");
      canvas.width = WIDTH;
      canvas.height = Math.max(1, Math.round((img.naturalHeight / img.naturalWidth) * WIDTH));
      const ctx = canvas.getContext("2d");
      if (!ctx) { reject(new Error("no canvas")); return; }
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      resolve(ctx.getImageData(0, 0, canvas.width, canvas.height).data);
    };
    img.onerror = () => reject(new Error("could not read a frame of the clip"));
    img.src = url;
  });
}

/** Mean difference of two frames' colours, in percent. @param {Uint8ClampedArray} a @param {Uint8ClampedArray} b */
export function difference(a, b) {
  const n = Math.min(a.length, b.length);
  let sum = 0;
  let count = 0;
  for (let i = 0; i < n; i += 4) {
    sum += Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]);
    count += 3;
  }
  return count ? Math.round((sum / count / 255) * 100) : 0;
}

/**
 * The clip's facts and its seam.
 * @param {string} id
 * @returns {Promise<{ frames: number, fps: number, seconds: number, seam: number }>}
 */
export async function seamOf(id) {
  const info = await api.generate.clip(id);
  const last = Math.max(0, info.frames - 1);
  const [first, end] = await Promise.all([pixels(api.generate.frameUrl(id, 0, WIDTH)), pixels(api.generate.frameUrl(id, last, WIDTH))]);
  return { frames: info.frames, fps: info.fps, seconds: info.seconds, seam: difference(first, end) };
}

/**
 * The later frame closest to the first, past a third of the clip: where one clean cycle ends.
 * @param {string} id
 * @param {{ frames: number, fps: number }} info
 * @returns {Promise<{ end: number, frame: number, seam: number }>}
 */
export async function findLoop(id, info) {
  const first = await pixels(api.generate.frameUrl(id, 0, WIDTH));
  const from = Math.max(1, Math.ceil(info.frames / 3));
  const step = Math.max(1, Math.floor((info.frames - from) / LOOKS));
  let best = { frame: info.frames - 1, seam: 101 };
  for (let at = from; at < info.frames; at += step) {
    const seam = difference(first, await pixels(api.generate.frameUrl(id, at, WIDTH)));
    if (seam < best.seam) best = { frame: at, seam };
  }
  // The range ends just before the frame that matches the first, so the cycle does not repeat it.
  return { ...best, end: info.fps ? Math.max(best.frame, 1) / info.fps : 0 };
}
