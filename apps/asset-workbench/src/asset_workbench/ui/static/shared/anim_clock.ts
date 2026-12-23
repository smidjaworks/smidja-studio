// Time for the animations of a page (anim_play.tsx draws them): the order frames play in, the
// frame shown at a moment, and one clock shared by every sprite of a view, so a page full of
// them stays in step and can be paused and stepped together.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { usePref } from "../lib/prefs.js";
import { w } from "../lib/i18n.js";
import type { Anim } from "./anim_decode.js";
import { PLAY_SPEEDS } from "./play_controls.js";

// A view's zoom: a whole number, or "fit" (fitZoom in anim_play.tsx).
export type Zoom = "fit" | number;
export type Behind = "checker" | "dark" | "light";

export const BEHIND: [Behind, string][] = [["checker", w("checker")], ["dark", w("dark")], ["light", w("light")]];
export const behindClass = (behind: Behind): string => "anim-behind-" + behind;
// An animation plays at a clip's speeds but the slowest.
export const SPEEDS: [number, string][] = PLAY_SPEEDS.slice(1);
const isSpeed = (value: unknown) => SPEEDS.some(([speed]) => speed === value);

// The order frames play in: straight through, or there and back.
export function sequence(count: number, pingpong: boolean): number[] {
  const there = Array.from({ length: count }, (_, at) => at);
  return pingpong && count > 2 ? [...there, ...there.slice(1, -1).reverse()] : there;
}

type FrameAtOptions = { fps?: number | null; pingpong?: boolean };

// The frame shown `time` ms in, moved on by `steps` frames; `fps` plays every frame for the same time.
export function frameAt(anim: Anim, time: number, steps = 0, { fps = null, pingpong = false }: FrameAtOptions = {}): number {
  const order = sequence(anim.frames.length, pingpong);
  const msOf = (at: number) => (fps ? 1000 / fps : anim.frames[at].ms);
  const total = order.reduce((sum, at) => sum + msOf(at), 0);
  let left = ((time % total) + total) % total;
  let place = 0;
  while (place < order.length - 1 && left >= msOf(order[place])) {
    left -= msOf(order[place]);
    place++;
  }
  return order[(((place + steps) % order.length) + order.length) % order.length];
}

// The time since it started, scaled by speed while playing, and the frames stepped by hand while
// paused. Sprites subscribe and redraw only when their own frame changes.
export type Clock = {
  time: number;
  steps: number;
  playing: boolean;
  speed: number;
  run: (playing: boolean, speed: number) => void;
  step: (by: number) => void;
  subscribe: (listener: () => void) => () => void;
  stop: () => void;
};

function createClock(): Clock {
  const listeners = new Set<() => void>();
  let last: number | null = null;
  let frameRequest = 0;
  const emit = () => listeners.forEach((listener) => listener());
  const tick = (now: number) => {
    if (last !== null) clock.time += (now - last) * clock.speed;
    last = now;
    emit();
    frameRequest = requestAnimationFrame(tick);
  };
  const clock: Clock = {
    time: 0,
    steps: 0,
    playing: true,
    speed: 1,
    run: (playing, speed) => {
      clock.speed = speed;
      if (playing === clock.playing && (frameRequest || !playing)) return;
      clock.playing = playing;
      cancelAnimationFrame(frameRequest);
      frameRequest = 0;
      last = null;
      if (playing) frameRequest = requestAnimationFrame(tick);
    },
    step: (by) => { clock.steps += by; emit(); },
    subscribe: (listener) => { listeners.add(listener); return () => { listeners.delete(listener); }; },
    stop: () => { cancelAnimationFrame(frameRequest); frameRequest = 0; },
  };
  return clock;
}

export type Playback = {
  clock: Clock;
  playing: boolean;
  setPlaying: (playing: boolean) => void;
  speed: number;
  setSpeed: (speed: number) => void;
  zoom: Zoom;
  setZoom: (zoom: Zoom) => void;
  behind: Behind;
  setBehind: (behind: Behind) => void;
  step: (by: number) => void;
};

// What is drawn behind a view's sprites, remembered for every view alike.
export function useBehind(): [Behind, (behind: Behind) => void] {
  const isBehind = (value: unknown) => BEHIND.some(([id]) => id === value);
  const [behind, setBehind] = usePref<Behind>("anim.behind", "checker", { valid: isBehind, scope: "global" });
  return [behind, setBehind];
}

// What a view of many sprites plays with: playing, speed, zoom and what is drawn behind them (the
// last three remembered under `key`), and the clock they share.
export function usePlayback(key: string, { zoom: zoomFallback = "fit" }: { zoom?: Zoom } = {}): Playback {
  const [playing, setPlaying] = useState(true);
  const [speed, setSpeed] = usePref(`${key}.speed`, 1, { valid: isSpeed, scope: "global" });
  const [zoom, setZoom] = usePref<Zoom>(`${key}.zoom`, zoomFallback, { scope: "global" });
  const [behind, setBehind] = useBehind();
  const clockRef = useRef<Clock | null>(null);
  if (!clockRef.current) clockRef.current = createClock();
  const clock = clockRef.current;
  useEffect(() => { clock.run(playing, speed); }, [playing, speed]);
  useEffect(() => () => clock.stop(), []);
  const step = (by: number) => {
    setPlaying(false);
    clock.step(by);
  };
  return { clock, playing, setPlaying, speed, setSpeed, zoom, setZoom, behind, setBehind, step };
}

// How one player is looked at, the view row under it (ViewBar in anim_play.tsx): speed, zoom, onion
// skin (the position before, faintly beneath), pixel grid and what is behind. A view without onion
// skin or a grid leaves them out, and the row then has no switch for them.
export type ViewChoices = {
  zoom: Zoom;
  setZoom: (zoom: Zoom) => void;
  behind: Behind;
  setBehind: (behind: Behind) => void;
  speed?: number;
  setSpeed?: (speed: number) => void;
  onion?: boolean;
  setOnion?: (on: boolean) => void;
  grid?: boolean;
  setGrid?: (on: boolean) => void;
};

// The zooms an editor's player offers (animate's, compose's); the lightbox goes further.
export const VIEW_ZOOMS: Zoom[] = ["fit", 1, 2, 4];
// Those of a character's views in the catalog (its line-ups, reel and sides), 3 among them.
export const CHARACTER_ZOOMS: Zoom[] = ["fit", 1, 2, 3, 4];

type ViewOptions = { zooms?: Zoom[]; grid?: boolean };

// The scale a player draws a picture of `size` at in a box of `width` × `height`: whole numbers
// while they fit, so pixels stay square; at a zoom of its own, that zoom.
export function fitScale(size: number[], width: number, height: number): number {
  const fit = Math.min(width / size[0], height / size[1]);
  return fit >= 1 ? Math.min(8, Math.floor(fit)) : fit;
}
export const viewScale = (zoom: Zoom, size: number[], width: number, height: number): number =>
  (zoom === "fit" ? fitScale(size, width, height) : zoom);

// A player's view choices, remembered for every project under `key` (`animate.view.zoom`, …);
// what is behind is every view's alike (useBehind). `zooms` are the ones its row offers.
export function useViewChoices(key: string, { zooms = VIEW_ZOOMS, grid: gridFallback = false }: ViewOptions = {}): Required<ViewChoices> {
  const [speed, setSpeed] = usePref(`${key}.speed`, 1, { valid: isSpeed, scope: "global" });
  const isZoom = (value: unknown) => zooms.includes(value as Zoom);
  const [zoom, setZoom] = usePref<Zoom>(`${key}.zoom`, "fit", { valid: isZoom, scope: "global" });
  const [onion, setOnion] = usePref(`${key}.onion`, false, { scope: "global" });
  const [grid, setGrid] = usePref(`${key}.grid`, gridFallback, { scope: "global" });
  const [behind, setBehind] = useBehind();
  return { speed, setSpeed, zoom, setZoom, onion, setOnion, grid, setGrid, behind, setBehind };
}
