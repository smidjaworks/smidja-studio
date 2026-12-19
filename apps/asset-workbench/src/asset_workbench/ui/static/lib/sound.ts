// How clips and tracks sound, everywhere (TODO canvas 2026-12-19, boards t12a-t12c): one volume and
// one mute for every player (the viewer's clip and track, a tile's track, a board's sound note, the
// catalog's sounds), and settings › sound's two switches: whether a clip opens muted, and whether a
// hover preview plays its sound. Global prefs, as the theme is (they belong to no game); a change
// redraws every player shown at once, the settings lying over them.
//
// A volume of 0 is not heard (lib/now_playing.ts), so a player at 0 neither stops nor is stopped.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { pref, setPref } from "./prefs.js";

export type Sound = {
  // 0 to 100.
  volume: number;
  muted: boolean;
  // Every clip opens muted, and unmuting one does not carry to the next.
  clipOpensMuted: boolean;
  // A hover preview plays its sound, unless something else is being heard.
  hoverSound: boolean;
};

const KEYS: Record<keyof Sound, string> = {
  volume: "sound.volume",
  muted: "sound.muted",
  clipOpensMuted: "sound.clip_opens_muted",
  hoverSound: "sound.hover_sound",
};
export const SOUND_DEFAULTS: Sound = { volume: 100, muted: false, clipOpensMuted: false, hoverSound: false };

const isBoolean = (value: unknown): boolean => typeof value === "boolean";
const isVolume = (value: unknown): boolean => typeof value === "number" && value >= 0 && value <= 100;
const listeners = new Set<() => void>();

export const sound = (): Sound => ({
  volume: pref(KEYS.volume, SOUND_DEFAULTS.volume, isVolume),
  muted: pref(KEYS.muted, SOUND_DEFAULTS.muted, isBoolean),
  clipOpensMuted: pref(KEYS.clipOpensMuted, SOUND_DEFAULTS.clipOpensMuted, isBoolean),
  hoverSound: pref(KEYS.hoverSound, SOUND_DEFAULTS.hoverSound, isBoolean),
});

// Keeps what changed, for every game, and tells every player.
export function setSound(change: Partial<Sound>): void {
  (Object.keys(change) as (keyof Sound)[]).forEach((key) => setPref(KEYS[key], change[key], { scope: "global" }));
  listeners.forEach((listener) => listener());
}

// settings › sound's reset all: every sound setting back to its default.
export const resetSound = (): void => setSound(SOUND_DEFAULTS);

// The sound as it stands, drawn again whenever it changes.
export function useSound(): Sound {
  const [, setTurn] = useState(0);
  useEffect(() => {
    const listener = (): void => setTurn((turn) => turn + 1);
    listeners.add(listener);
    return () => { listeners.delete(listener); };
  }, []);
  return sound();
}

// The volume a media element takes: 0 to 1.
export const gainOf = (volume: number): number => Math.min(1, Math.max(0, volume / 100));
