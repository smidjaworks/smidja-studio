"use strict";

// Playing animation files (gif, apng, webp) frame by frame, on a clock shared by every sprite on
// the page, so a page full of them stays in step and can be paused and stepped together. The
// browser decodes the file (ImageDecoder): each frame as a bitmap with its own duration, and the
// box its opaque pixels fill, which is where the character stands and how tall it is. Where the
// browser cannot decode, a sprite is the file in a plain <img>, playing on its own.
//
//   const playback = usePlayback("catalog.reel");      // playing, speed, zoom, behind; the clock
//   <PlayBar playback=${playback} zooms=${[1, 2, 4]} />
//   <Sprite url=${url} clock=${playback.clock} zoom=${2} mirror />

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { usePref } from "../lib/prefs.js";
import { t } from "../lib/i18n.js";
import { Segmented } from "../ui/toggles.js";
import { IconPause, IconPlay, IconStepBack, IconStepForward } from "../ui/icons.js";

// ---- decoding ---------------------------------------------------------------------------------------

const decoded = new Map(); // url -> Promise<anim | null>
const SHORTEST = 20; // ms; a browser plays a frame said to be shorter as 100 ms, and so does this
const MEASURED = 32; // frames looked at for the opaque box

// The opaque box of every frame together: {left, top, right, bottom}, inclusive, or null when
// every pixel is clear.
function opaqueBox(frames, width, height) {
  const canvas = new OffscreenCanvas(width, height);
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  let box = null;
  for (const frame of frames.slice(0, MEASURED)) {
    ctx.clearRect(0, 0, width, height);
    ctx.drawImage(frame.bitmap, 0, 0);
    const pixels = ctx.getImageData(0, 0, width, height).data;
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        if (pixels[(y * width + x) * 4 + 3] < 24) continue;
        if (!box) box = { left: x, top: y, right: x, bottom: y };
        else {
          if (x < box.left) box.left = x;
          if (x > box.right) box.right = x;
          if (y < box.top) box.top = y;
          if (y > box.bottom) box.bottom = y;
        }
      }
    }
  }
  return box;
}

async function decode(url) {
  if (typeof ImageDecoder === "undefined") return null;
  const response = await fetch(url);
  if (!response.ok) throw new Error(`could not read ${url}`);
  const type = (response.headers.get("content-type") || "").split(";")[0].trim();
  if (!type || !(await ImageDecoder.isTypeSupported(type))) return null;
  const decoder = new ImageDecoder({ data: await response.arrayBuffer(), type });
  try {
    await decoder.tracks.ready;
    const count = decoder.tracks.selectedTrack.frameCount;
    const frames = [];
    for (let at = 0; at < count; at++) {
      const { image } = await decoder.decode({ frameIndex: at });
      const ms = image.duration ? image.duration / 1000 : 100;
      frames.push({ bitmap: await createImageBitmap(image), ms: ms < SHORTEST ? 100 : ms });
      image.close();
    }
    const width = frames[0].bitmap.width;
    const height = frames[0].bitmap.height;
    const total = frames.reduce((sum, f) => sum + f.ms, 0);
    return { frames, width, height, total, fps: Math.round((frames.length * 1000) / total), box: opaqueBox(frames, width, height) };
  } finally {
    decoder.close();
  }
}

// A sheet's animation plays as a file does. `draw` is what the server says a slot draws
// (services/levels.py, drawing): the sheet's picture and, per frame, its rectangle there, where it
// sits in its untrimmed frame and how long it shows. Its url is a name standing for it here.
const sheets = new Map(); // "sheet:..." -> draw
export function sheetAnimUrl(draw) {
  const url = `sheet:${draw.image}#${JSON.stringify([draw.frames, draw.durations])}`;
  sheets.set(url, draw);
  return url;
}

async function cut(draw) {
  const response = await fetch(draw.image);
  if (!response.ok) throw new Error(`could not read ${draw.image}`);
  const sheet = await createImageBitmap(await response.blob());
  const width = Math.max(...draw.frames.map((f) => f.sw));
  const height = Math.max(...draw.frames.map((f) => f.sh));
  const frames = [];
  for (const [i, f] of draw.frames.entries()) {
    const canvas = new OffscreenCanvas(width, height);
    canvas.getContext("2d").drawImage(sheet, f.x, f.y, f.w, f.h, f.ox, f.oy, f.w, f.h);
    const ms = draw.durations[i] || 100;
    frames.push({ bitmap: canvas.transferToImageBitmap(), ms: ms < SHORTEST ? 100 : ms });
  }
  sheet.close();
  const total = frames.reduce((sum, f) => sum + f.ms, 0);
  return { frames, width, height, total, fps: Math.round((frames.length * 1000) / total), box: opaqueBox(frames, width, height) };
}

// An animation file, decoded once for the whole page: undefined while it is read, null when the
// browser cannot decode it (show the file itself), else {frames, width, height, total, fps, box}.
export function loadAnim(url) {
  if (!decoded.has(url)) {
    const read = url.startsWith("sheet:") ? cut(sheets.get(url)) : decode(url);
    decoded.set(url, read.catch(() => null));
  }
  return decoded.get(url);
}

export function useAnim(url) {
  const [anim, setAnim] = useState(undefined);
  useEffect(() => {
    if (!url) { setAnim(null); return undefined; }
    let live = true;
    setAnim(undefined);
    loadAnim(url).then((a) => live && setAnim(a));
    return () => { live = false; };
  }, [url]);
  return anim;
}

// Several at once, for a view that lays them out by their sizes: {url: anim | undefined | null}.
export function useAnims(urls) {
  const key = urls.join("\n");
  const [anims, setAnims] = useState({});
  useEffect(() => {
    let live = true;
    urls.forEach((url) => loadAnim(url).then((a) => live && setAnims((now) => ({ ...now, [url]: a }))));
    return () => { live = false; };
  }, [key]);
  return anims;
}

// How tall the opaque part stands, in the file's pixels, or null when it is all clear.
export const standsOf = (anim) => (anim && anim.box ? anim.box.bottom - anim.box.top + 1 : null);
// How far a measured height may be from a character's set standing height before it is said.
export const HEIGHT_OFF = 0.1;
// Whether an animation stands off its character's set standing height (false when either is unknown).
export const standsOff = (anim, standing) => {
  const stands = standsOf(anim);
  return !!(stands && standing && Math.abs(stands - standing) / standing > HEIGHT_OFF);
};

// ---- time -------------------------------------------------------------------------------------------

// The order frames play in: straight through, or there and back.
export function sequence(count, pingpong) {
  const there = Array.from({ length: count }, (_, i) => i);
  return pingpong && count > 2 ? [...there, ...there.slice(1, -1).reverse()] : there;
}

// The frame shown `t` ms in, moved on by `steps` frames; `fps` plays every frame for the same time.
export function frameAt(anim, t, steps = 0, { fps = null, pingpong = false } = {}) {
  const order = sequence(anim.frames.length, pingpong);
  const ms = (i) => (fps ? 1000 / fps : anim.frames[i].ms);
  const total = order.reduce((sum, i) => sum + ms(i), 0);
  let left = ((t % total) + total) % total;
  let pos = 0;
  while (pos < order.length - 1 && left >= ms(order[pos])) { left -= ms(order[pos]); pos++; }
  return order[(((pos + steps) % order.length) + order.length) % order.length];
}

// One clock for a page: the time since it started, scaled by speed while playing, and the frames
// stepped by hand while paused. Sprites subscribe and redraw only when their own frame changes.
function createClock() {
  const subs = new Set();
  const clock = { t: 0, steps: 0, playing: true, speed: 1 };
  let last = null;
  let raf = 0;
  const emit = () => subs.forEach((fn) => fn());
  const tick = (now) => {
    if (last !== null) clock.t += (now - last) * clock.speed;
    last = now;
    emit();
    raf = requestAnimationFrame(tick);
  };
  clock.run = (playing, speed) => {
    clock.speed = speed;
    if (playing === clock.playing && (raf || !playing)) return;
    clock.playing = playing;
    cancelAnimationFrame(raf);
    raf = 0;
    last = null;
    if (playing) raf = requestAnimationFrame(tick);
  };
  clock.step = (by) => { clock.steps += by; emit(); };
  clock.subscribe = (fn) => { subs.add(fn); return () => subs.delete(fn); };
  clock.stop = () => { cancelAnimationFrame(raf); raf = 0; };
  return clock;
}

// What a view of many sprites plays with: playing, speed, zoom and what is drawn behind them (the
// last three remembered under `key`), and the clock they share.
export function usePlayback(key, { zoom: zoomFallback = "fit" } = {}) {
  const [playing, setPlaying] = useState(true);
  const [speed, setSpeed] = usePref(`${key}.speed`, 1, { valid: (v) => [0.5, 1, 2].includes(v), scope: "global" });
  const [zoom, setZoom] = usePref(`${key}.zoom`, zoomFallback, { scope: "global" });
  const [behind, setBehind] = usePref("anim.behind", "checker", { valid: (v) => BEHIND.some(([id]) => id === v), scope: "global" });
  const clock = useRef(null);
  if (!clock.current) clock.current = createClock();
  useEffect(() => { clock.current.run(playing, speed); }, [playing, speed]);
  useEffect(() => () => clock.current.stop(), []);
  const step = (by) => { setPlaying(false); clock.current.step(by); };
  return { clock: clock.current, playing, setPlaying, speed, setSpeed, zoom, setZoom, behind, setBehind, step };
}

// ---- drawing ----------------------------------------------------------------------------------------

export const BEHIND = [["checker", "checker"], ["dark", "dark"], ["light", "light"]];
export const behindClass = (behind) => "anim-behind-" + behind;

// One frame on a canvas at `zoom`, pixels kept square; `onion` draws the frame before it faintly
// beneath, `grid` a line around every pixel once they are big enough to see.
export function drawFrame(canvas, anim, index, { zoom = 1, mirror = false, onion = null, grid = false } = {}) {
  const w = Math.max(1, Math.round(anim.width * zoom));
  const h = Math.max(1, Math.round(anim.height * zoom));
  if (canvas.width !== w) canvas.width = w;
  if (canvas.height !== h) canvas.height = h;
  const ctx = canvas.getContext("2d");
  ctx.imageSmoothingEnabled = false;
  ctx.clearRect(0, 0, w, h);
  ctx.save();
  if (mirror) { ctx.translate(w, 0); ctx.scale(-1, 1); }
  if (onion !== null && onion !== index) {
    ctx.globalAlpha = 0.25;
    ctx.drawImage(anim.frames[onion].bitmap, 0, 0, w, h);
    ctx.globalAlpha = 1;
  }
  ctx.drawImage(anim.frames[index].bitmap, 0, 0, w, h);
  ctx.restore();
  if (grid && zoom >= 6) {
    ctx.strokeStyle = "rgba(128, 128, 128, 0.25)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let x = 0; x <= anim.width; x++) { const at = Math.round(x * zoom) + 0.5; ctx.moveTo(at, 0); ctx.lineTo(at, h); }
    for (let y = 0; y <= anim.height; y++) { const at = Math.round(y * zoom) + 0.5; ctx.moveTo(0, at); ctx.lineTo(w, at); }
    ctx.stroke();
  }
}

// A sprite playing on `clock` (or showing frame `index`, when given). `anim` may be passed by a view
// that already holds it; else the file at `url` is read. Undecodable files play as a plain <img>.
export function Sprite({ url, anim: given, clock = null, index = null, zoom = 1, mirror = false, alt = "", className = "", style }) {
  const read = useAnim(given === undefined ? url : null);
  const anim = given === undefined ? read : given;
  const canvas = useRef(null);
  const shown = useRef(-1);
  useEffect(() => {
    if (!anim || !canvas.current) return undefined;
    shown.current = -1;
    const draw = () => {
      const at = index !== null ? index : clock ? frameAt(anim, clock.t, clock.steps) : 0;
      if (at === shown.current) return;
      shown.current = at;
      drawFrame(canvas.current, anim, at, { zoom, mirror });
    };
    draw();
    return clock && index === null ? clock.subscribe(draw) : undefined;
  }, [anim, clock, index, zoom, mirror]);
  if (anim === undefined) return html`<span class=${"anim-sprite loading " + className} style=${style}></span>`;
  if (anim === null) {
    return url && !url.startsWith("sheet:")
      ? html`<img class=${"anim-sprite px " + className + (mirror ? " flip" : "")} src=${url} alt=${alt} style=${style} />` : null;
  }
  return html`<canvas ref=${canvas} class=${"anim-sprite " + className} role="img" aria-label=${alt} style=${style}></canvas>`;
}

// The zoom "fit" means for files at most `tallest` px high: the largest whole zoom that keeps them
// under `room` px, so every sprite of a view still has one zoom and their sizes compare.
export const fitZoom = (zoom, tallest, room) => (zoom === "fit" ? Math.max(1, Math.floor(room / Math.max(1, tallest))) : zoom);

// A frame back, play / pause and a frame on: the one play control under every picture (sheet
// canvas, P2). `keys` names the keys in the titles (the player has them): true for the arrows and
// space, "space" for space alone. `disabled` greys all three (nothing to play); `children`, the
// "6 / 11" counter, sits after them.
/**
 * @param {{ playing: boolean, onToggle: () => void, onStep: (by: number) => void, keys?: boolean | string, disabled?: boolean, children?: Children }} props
 */
export function Transport({ playing, onToggle, onStep, keys = false, disabled = false, children = null }) {
  const say = (what, key) => (keys === true || keys === key ? t("{what} ({key})", { what, key }) : what);
  const back = t("a frame back");
  const on = t("a frame on");
  const play = playing ? t("pause") : t("play");
  return html`<span class="anim-transport">
    <button type="button" class="icon-btn" aria-label=${back} title=${say(back, "←")} disabled=${disabled} onClick=${() => onStep(-1)}><${IconStepBack} size="md" /></button>
    <button type="button" class="icon-btn anim-play" aria-label=${play} title=${say(play, "space")} disabled=${disabled}
      onClick=${onToggle}>${playing ? html`<${IconPause} size="md" />` : html`<${IconPlay} size="md" />`}</button>
    <button type="button" class="icon-btn" aria-label=${on} title=${say(on, "→")} disabled=${disabled} onClick=${() => onStep(1)}><${IconStepForward} size="md" /></button>
    ${children != null && children !== false && html`<span class="count anim-at">${children}</span>`}
  </span>`;
}

// Play / pause, a frame back and on, speed, zoom and what is behind, for every sprite of a view.
// `zooms` are the zooms offered; `extra` goes at the end of the bar.
export function PlayBar({ playback, zooms = ["fit", 1, 2, 4], extra = null }) {
  const { playing, setPlaying, speed, setSpeed, zoom, setZoom, behind, setBehind, step } = playback;
  return html`<div class="anim-bar" role="toolbar" aria-label="playback">
    <${Transport} playing=${playing} onToggle=${() => setPlaying(!playing)} onStep=${step} />
    <${Segmented} label="speed" value=${speed} onChange=${setSpeed} options=${[[0.5, "½×"], [1, "1×"], [2, "2×"]]} />
    <span class="hint">zoom</span>
    <${Segmented} label="zoom" value=${zoom} onChange=${setZoom} options=${zooms.map((z) => [z, z === "fit" ? "fit" : `${z}×`])} />
    <span class="hint">behind</span>
    <${Segmented} label="behind" value=${behind} onChange=${setBehind} options=${BEHIND} />
    ${extra}
  </div>`;
}
