// The colour arithmetic ColorBox (ui/color_box.tsx) needs, as plain functions: "#rrggbb" read
// and written, RGB to HSV and back, the sliders a mode shows, and the last colours picked
// anywhere, kept in the browser.

import { clamp } from "../lib/format.js";
import { w } from "../lib/i18n.js";
import { pref, setPref } from "../lib/prefs.js";

export type Rgb = { r: number; g: number; b: number };
// h in degrees, s and v from 0 to 100.
export type Hsv = { h: number; s: number; v: number };
export type SliderMode = "hsv" | "rgb";

// The colours picked last, newest first: a choice of the page kept with the others (lib/prefs.ts),
// the same in every game.
const RECENTS_KEY = "colour.recents";
const RECENTS_MAX = 10;
const HUES = "#f00, #ff0, #0f0, #0ff, #00f, #f0f, #f00";

const hexByte = (byte: number): string => Math.round(byte).toString(16).padStart(2, "0");

export const toHex = ({ r, g, b }: Rgb): string => `#${hexByte(r)}${hexByte(g)}${hexByte(b)}`;

export function parseHex(text: unknown): Rgb | null {
  const match = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(String(text ?? "").trim());
  if (!match) return null;
  const digits = match[1].length === 3 ? [...match[1]].map((digit) => digit + digit).join("") : match[1];
  return { r: parseInt(digits.slice(0, 2), 16), g: parseInt(digits.slice(2, 4), 16), b: parseInt(digits.slice(4, 6), 16) };
}

export function rgbToHsv({ r, g, b }: Rgb): Hsv {
  const [red, green, blue] = [r / 255, g / 255, b / 255];
  const max = Math.max(red, green, blue);
  const spread = max - Math.min(red, green, blue);
  let hue = 0;
  if (spread) hue = max === red ? ((green - blue) / spread) % 6 : max === green ? (blue - red) / spread + 2 : (red - green) / spread + 4;
  return { h: (hue * 60 + 360) % 360, s: max ? (spread / max) * 100 : 0, v: max * 100 };
}

function hsvToRgb({ h, s, v }: Hsv): Rgb {
  const saturation = s / 100;
  const value = v / 100;
  const channel = (offset: number) => {
    const k = (offset + h / 60) % 6;
    return 255 * (value - value * saturation * Math.max(0, Math.min(k, 4 - k, 1)));
  };
  return { r: channel(5), g: channel(3), b: channel(1) };
}

export const hsvHex = (hsv: Hsv): string => toHex(hsvToRgb(hsv));

// The hues a model paints "magenta" and "green" in, and how full they stay: magenta strays towards
// pink, seldom towards purple, and green pales. The server's copy is
// background-remover's `is_key_colour`.
const KEY_HUES = [{ from: 285, to: 330 }, { from: 100, to: 140 }];
const KEY_LEAST = { s: 65, v: 70 };

/** Whether a colour is one no sprite is likely to hold: a full magenta or green, the colours a
 * background is asked for to be keyed. */
export function isKeyColour(rgb: Rgb): boolean {
  const { h, s, v } = rgbToHsv(rgb);
  return s >= KEY_LEAST.s && v >= KEY_LEAST.v && KEY_HUES.some(({ from, to }) => h >= from && h <= to);
}

// A grey has no hue and black no saturation either, so those are kept from where the picker was.
export function hsvToward(rgb: Rgb, was: Hsv): Hsv {
  const next = rgbToHsv(rgb);
  if (next.v === 0) return { ...was, v: 0 };
  return next.s === 0 ? { ...next, h: was.h } : next;
}

export function loadRecents(): string[] {
  const list = pref<unknown>(RECENTS_KEY, []);
  return Array.isArray(list) ? list.filter((colour): colour is string => typeof colour === "string" && !!parseHex(colour)) : [];
}

export function keepRecent(hex: string): string[] {
  const list = [hex, ...loadRecents().filter((colour) => colour !== hex)].slice(0, RECENTS_MAX);
  setPref(RECENTS_KEY, list, { scope: "global" });
  return list;
}

// One slider of the picker: its short name, its accessible name, where it is, its top and its
// track's colours; `onChange` takes its new place.
export type Slider = { short: string; name: string; value: number; max: number; background: string; onChange: (to: number) => void };

const gradient = (from: Rgb, to: Rgb) => `linear-gradient(to right, ${toHex(from)}, ${toHex(to)})`;

// H, S and V, or R, G and B, each moving the colour by `set` (a change to the HSV).
export function slidersFor(mode: SliderMode, hsv: Hsv, set: (change: Partial<Hsv>) => void): Slider[] {
  if (mode === "hsv") {
    return [
      { short: "H", name: w("hue"), value: hsv.h, max: 360, background: `linear-gradient(to right, ${HUES})`, onChange: (h) => set({ h }) },
      { short: "S", name: w("saturation"), value: hsv.s, max: 100, background: gradient(hsvToRgb({ ...hsv, s: 0 }), hsvToRgb({ ...hsv, s: 100 })), onChange: (s) => set({ s }) },
      { short: "V", name: w("value"), value: hsv.v, max: 100, background: gradient(hsvToRgb({ ...hsv, v: 0 }), hsvToRgb({ ...hsv, v: 100 })), onChange: (v) => set({ v }) },
    ];
  }
  const rgb = hsvToRgb(hsv);
  const names = { r: w("red"), g: w("green"), b: w("blue") };
  return (["r", "g", "b"] as const).map((channel) => ({
    short: channel.toUpperCase(), name: names[channel], value: rgb[channel], max: 255,
    background: gradient({ ...rgb, [channel]: 0 }, { ...rgb, [channel]: 255 }),
    onChange: (to: number) => set(hsvToward({ ...rgb, [channel]: to }, hsv)),
  }));
}

// Follows a press on `event.currentTarget` until release, as fractions of its width and height.
export function dragOn(event: PointerEvent, onMove: (x: number, y: number) => void): void {
  event.preventDefault();
  const element = event.currentTarget as HTMLElement;
  element.focus();
  const follow = (moved: PointerEvent) => {
    const box = element.getBoundingClientRect();
    onMove(clamp((moved.clientX - box.left) / box.width, 0, 1), clamp((moved.clientY - box.top) / box.height, 0, 1));
  };
  element.setPointerCapture(event.pointerId);
  follow(event);
  element.onpointermove = follow;
  element.onpointerup = element.onpointercancel = () => { element.onpointermove = null; };
}

const ARROW_STEPS: Record<string, [number, number]> = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] };

// Arrow keys as a step on two axes: [x, y], y up; shift steps ten. Handled keys go no further,
// so the page under the picker does not move its frame as well.
export function arrowStep(event: KeyboardEvent): [number, number] | null {
  const step = ARROW_STEPS[event.key];
  if (!step) return null;
  event.preventDefault();
  event.stopPropagation();
  const by = event.shiftKey ? 10 : 1;
  return [step[0] * by, step[1] * by];
}
