// Reading animation files (gif, apng, webp) into frames, once for the whole page (anim_play.tsx
// plays them). The browser decodes the file (ImageDecoder): each frame as a bitmap with its own
// duration, and the box its opaque pixels fill, which is where the character stands and how tall
// it is. A sheet's animation is cut from the sheet's picture instead, and then plays as a file does.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { getBlob } from "../lib/api.js";
import { DEFAULT_FRAME_MS } from "../lib/player.js";

type AnimFrame = { bitmap: ImageBitmap; ms: number };
// Inclusive, in the file's pixels.
type OpaqueBox = { left: number; top: number; right: number; bottom: number };
export type Anim = {
  frames: AnimFrame[];
  width: number;
  height: number;
  total: number;
  fps: number;
  box: OpaqueBox | null;
};
// undefined while the file is read, null when the browser cannot decode it, else the frames.
export type AnimState = Anim | null | undefined;

// One frame's rectangle on the sheet, where it sits in its untrimmed frame, and that frame's size.
type SheetCell = { x: number; y: number; w: number; h: number; ox: number; oy: number; sw: number; sh: number };
// What the server says a slot draws (features/catalog/levels.py, drawing).
export type SheetDraw = { image: string; frames: SheetCell[]; durations: number[] };

// ImageDecoder is Chromium's alone, so TypeScript's DOM types leave it out: the part used here.
type DecodedImage = { image: VideoFrame };
type FrameDecoder = {
  tracks: { ready: Promise<void>; selectedTrack: { frameCount: number } };
  decode: (options: { frameIndex: number }) => Promise<DecodedImage>;
  close: () => void;
};
type FrameDecoderClass = {
  new (init: { data: ArrayBuffer; type: string }): FrameDecoder;
  isTypeSupported: (type: string) => Promise<boolean>;
};
const ImageDecoderClass = (globalThis as { ImageDecoder?: FrameDecoderClass }).ImageDecoder;

// The animations decoded most lately, the oldest let go past KEPT (a player still showing one keeps
// its frames; the rest are the garbage collector's).
const decoded = new Map<string, Promise<Anim | null>>();
const KEPT = 64;
const SHORTEST = 20; // ms; a browser plays a frame said to be shorter as 100 ms, and so does this
const MEASURED = 32; // frames looked at for the opaque box
const OPAQUE_FROM = 24; // the alpha a pixel counts as opaque from

const playedMs = (ms: number): number => (ms < SHORTEST ? DEFAULT_FRAME_MS : ms);

function grow(box: OpaqueBox | null, x: number, y: number): OpaqueBox {
  if (!box) return { left: x, top: y, right: x, bottom: y };
  if (x < box.left) box.left = x;
  if (x > box.right) box.right = x;
  if (y < box.top) box.top = y;
  if (y > box.bottom) box.bottom = y;
  return box;
}

// `box` grown by every opaque pixel of one frame's RGBA `pixels`.
function growByPixels(box: OpaqueBox | null, pixels: Uint8ClampedArray, width: number, height: number): OpaqueBox | null {
  let grown = box;
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      if (pixels[(y * width + x) * 4 + 3] >= OPAQUE_FROM) grown = grow(grown, x, y);
    }
  }
  return grown;
}

// The opaque box of every frame together, or null when every pixel is clear.
function opaqueBox(frames: AnimFrame[], width: number, height: number): OpaqueBox | null {
  const canvas = new OffscreenCanvas(width, height);
  const context = canvas.getContext("2d", { willReadFrequently: true });
  if (!context) return null;
  let box: OpaqueBox | null = null;
  for (const frame of frames.slice(0, MEASURED)) {
    context.clearRect(0, 0, width, height);
    context.drawImage(frame.bitmap, 0, 0);
    box = growByPixels(box, context.getImageData(0, 0, width, height).data, width, height);
  }
  return box;
}

function animOf(frames: AnimFrame[], width: number, height: number): Anim {
  const total = frames.reduce((sum, frame) => sum + frame.ms, 0);
  const fps = Math.round((frames.length * 1000) / total);
  return { frames, width, height, total, fps, box: opaqueBox(frames, width, height) };
}

async function decodeFrames(decoder: FrameDecoder): Promise<AnimFrame[]> {
  await decoder.tracks.ready;
  const count = decoder.tracks.selectedTrack.frameCount;
  const frames: AnimFrame[] = [];
  for (let at = 0; at < count; at++) {
    const { image } = await decoder.decode({ frameIndex: at });
    const ms = image.duration ? image.duration / 1000 : DEFAULT_FRAME_MS;
    frames.push({ bitmap: await createImageBitmap(image), ms: playedMs(ms) });
    image.close();
  }
  return frames;
}

async function decode(url: string): Promise<Anim | null> {
  if (!ImageDecoderClass) return null;
  const response = await fetch(url);
  if (!response.ok) throw new Error(`could not read ${url}`);
  const type = (response.headers.get("content-type") || "").split(";")[0].trim();
  if (!type || !(await ImageDecoderClass.isTypeSupported(type))) return null;
  const decoder = new ImageDecoderClass({ data: await response.arrayBuffer(), type });
  try {
    const frames = await decodeFrames(decoder);
    return animOf(frames, frames[0].bitmap.width, frames[0].bitmap.height);
  } finally {
    decoder.close();
  }
}

// A sheet's animation plays as a file does: its url is a name standing for its draw here.
const sheets = new Map<string, SheetDraw>();
export function sheetAnimUrl(draw: SheetDraw): string {
  const url = `sheet:${draw.image}#${JSON.stringify([draw.frames, draw.durations])}`;
  kept(sheets, url, draw, KEPT * 4); // small, and a draw let go cannot be cut again
  return url;
}

// `key` set to `value` as the newest of `map`, its oldest let go past `most`.
function kept<V>(map: Map<string, V>, key: string, value: V, most = KEPT): void {
  map.delete(key);
  map.set(key, value);
  while (map.size > most) map.delete(map.keys().next().value as string);
}

async function cut(draw: SheetDraw): Promise<Anim> {
  const sheet = await createImageBitmap(await getBlob(draw.image));
  const width = Math.max(...draw.frames.map((cell) => cell.sw));
  const height = Math.max(...draw.frames.map((cell) => cell.sh));
  const frames = draw.frames.map((cell, at) => {
    const canvas = new OffscreenCanvas(width, height);
    canvas.getContext("2d")?.drawImage(sheet, cell.x, cell.y, cell.w, cell.h, cell.ox, cell.oy, cell.w, cell.h);
    return { bitmap: canvas.transferToImageBitmap(), ms: playedMs(draw.durations[at] || DEFAULT_FRAME_MS) };
  });
  sheet.close();
  return animOf(frames, width, height);
}

// An animation file, decoded once for the whole page: null when the browser cannot decode it
// (show the file itself), else its frames.
export function loadAnim(url: string): Promise<Anim | null> {
  let read = decoded.get(url);
  if (!read) {
    const draw = sheets.get(url);
    const reading = url.startsWith("sheet:") ? (draw ? cut(draw) : Promise.reject(new Error("no such sheet draw"))) : decode(url);
    // A file that cannot be read is shown as the file itself, and read again next time.
    const asked: Promise<Anim | null> = reading.catch(() => {
      if (decoded.get(url) === asked) decoded.delete(url);
      return null;
    });
    read = asked;
  }
  kept(decoded, url, read);
  return read;
}

export function useAnim(url: string | null | undefined): AnimState {
  const [anim, setAnim] = useState<AnimState>(undefined);
  useEffect(() => {
    if (!url) {
      setAnim(null);
      return undefined;
    }
    let isLive = true;
    setAnim(undefined);
    loadAnim(url).then((read) => isLive && setAnim(read));
    return () => { isLive = false; };
  }, [url]);
  return anim;
}

// Several at once, for a view that lays them out by their sizes: {url: anim | undefined | null}.
export function useAnims(urls: string[]): Record<string, AnimState> {
  const key = urls.join("\n");
  const [anims, setAnims] = useState<Record<string, AnimState>>({});
  useEffect(() => {
    let isLive = true;
    urls.forEach((url) => loadAnim(url).then((read) => isLive && setAnims((now) => ({ ...now, [url]: read }))));
    return () => { isLive = false; };
  }, [key]);
  return anims;
}

// How tall the opaque part stands, in the file's pixels, or null when it is all clear.
export const standsOf = (anim: AnimState): number | null => (anim && anim.box ? anim.box.bottom - anim.box.top + 1 : null);
// How far a file's clear rows hang under its feet at `zoom`: a sprite stands on a floor by its lowest
// opaque pixel, so they go below the line.
export const clearUnder = (anim: AnimState, zoom: number): number => (anim && anim.box ? (anim.height - 1 - anim.box.bottom) * zoom : 0);
// How far a measured height may be from a character's set standing height before it is said.
export const HEIGHT_OFF = 0.1;
// Whether an animation stands off its character's set standing height (false when either is unknown).
export const standsOff = (anim: AnimState, standing: number | null | undefined): boolean => {
  const stands = standsOf(anim);
  return !!(stands && standing && Math.abs(stands - standing) / standing > HEIGHT_OFF);
};
