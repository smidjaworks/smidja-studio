// A track's sound and waveform, for track_player.tsx to draw. An <audio> element's state, with
// what the person set for every track (loop, speed) and the volume and mute every player shares
// (lib/sound.ts: the viewer's, a tile's, a board's sound note, the catalog's sounds); one thing is heard at a time, page-wide
// (lib/now_playing.ts). The waveform's peaks are asked of the server (`GET /generate/peaks/{id}`,
// `/library/peaks/{id}`), or decoded in the browser for a file with no such route.
//
// The track plays on its <audio> element's own clock, not lib/player.ts's loop of drawn frames.

import type { RefObject } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { usePref } from "../lib/prefs.js";
import { gainOf, setSound, useSound } from "../lib/sound.js";
import { clamp } from "../lib/format.js";
import * as api from "../lib/api.js";
import { useNowPlaying } from "../lib/now_playing.js";

export type AudioRef = RefObject<HTMLAudioElement | null>;

// Each tile's play toggle by render id, so the gallery's `p` plays the track under its cursor.
const toggles = new Map<string, () => void>();

export const toggleTrack = (id: string): boolean => {
  const toggle = toggles.get(id);
  if (toggle) toggle();
  return !!toggle;
};

// Registers a tile's toggle under its id while the tile is shown.
export function useTrackToggle(id: string, toggle: () => void): void {
  useEffect(() => {
    toggles.set(id, toggle);
    return () => { if (toggles.get(id) === toggle) toggles.delete(id); };
  });
}

const SPEEDS = [1, 1.25, 1.5, 0.75];
const EVENTS = ["play", "pause", "ended", "timeupdate", "loadedmetadata", "durationchange"];

export type AudioState = { isPlaying: boolean; at: number; length: number };

// The element's state, followed through its events.
function useAudioState(ref: AudioRef): AudioState {
  const [state, setState] = useState<AudioState>({ isPlaying: false, at: 0, length: NaN });
  useEffect(() => {
    const audio = ref.current;
    if (!audio) return undefined;
    const update = () => setState({ isPlaying: !audio.paused, at: audio.currentTime, length: audio.duration });
    EVENTS.forEach((name) => audio.addEventListener(name, update));
    return () => {
      EVENTS.forEach((name) => audio.removeEventListener(name, update));
    };
  }, []);
  return state;
}

const isBoolean = (value: unknown) => typeof value === "boolean";

function useAudioPrefs(ref: AudioRef) {
  const [loop, setLoop] = usePref("track.loop", false, { valid: isBoolean });
  const [speed, setSpeed] = usePref("track.speed", 1, { valid: (value: unknown) => SPEEDS.includes(value as number) });
  const { volume, muted } = useSound();
  useEffect(() => {
    const audio = ref.current;
    if (!audio) return;
    audio.loop = loop;
    audio.playbackRate = speed;
    audio.volume = gainOf(volume);
    audio.muted = muted;
  }, [loop, speed, muted, volume]);
  const nextSpeed = () => setSpeed(SPEEDS[(SPEEDS.indexOf(speed) + 1) % SPEEDS.length]);
  const setMuted = (isMuted: boolean) => setSound({ muted: isMuted });
  const setVolume = (next: number) => setSound({ volume: next });
  return { loop, setLoop, speed, nextSpeed, muted, setMuted, volume, setVolume };
}

export type Audio = ReturnType<typeof useAudio>;

// An <audio> element's state, and what the person set for every track (loop, speed, volume, mute).
export function useAudio(ref: AudioRef) {
  const state = useAudioState(ref);
  const prefs = useAudioPrefs(ref);
  useNowPlaying(ref);
  const toggle = () => {
    const audio = ref.current;
    if (!audio) return;
    if (audio.paused) audio.play().catch(() => {}); // a track the browser cannot play stays paused
    else audio.pause();
  };
  const seekTo = (fraction: number) => {
    const audio = ref.current;
    if (audio && audio.duration > 0) audio.currentTime = clamp(fraction, 0, 1) * audio.duration;
  };
  const nudge = (seconds: number) => {
    const audio = ref.current;
    if (audio && audio.duration > 0) audio.currentTime = clamp(audio.currentTime + seconds, 0, audio.duration);
  };
  return { state, toggle, seekTo, nudge, ...prefs };
}

export type Peaks = { peaks: number[]; seconds: number };
const NO_PEAKS: Peaks = { peaks: [], seconds: NaN };

// The peaks of a render's or a library entry's file, asked of the server; null for a file served
// from elsewhere, which the page decodes itself.
const askPeaks = (src: string, bars: number): Promise<Peaks> | null => {
  const match = /^\/(generate|library)\/image\/([^/?#]+)/.exec(src || "");
  return match ? api[match[1] as "generate" | "library"].peaks(match[2], bars) : null;
};

// The loudest of each of `bars` stretches of `data`, the loudest of all as 1.
function peaksOf(data: Float32Array, bars: number): number[] {
  const step = Math.max(1, Math.floor(data.length / bars));
  const highs: number[] = [];
  for (let bar = 0; bar < bars; bar++) {
    let high = 0;
    for (let at = bar * step, end = Math.min(data.length, at + step); at < end; at += 8) high = Math.max(high, Math.abs(data[at]));
    highs.push(high);
  }
  const loudest = Math.max(...highs) || 1;
  return highs.map((high) => high / loudest);
}

// The file read and decoded here, for a track no route has peaks of.
function decodePeaks(src: string, bars: number): Promise<Peaks> {
  const Context = window.AudioContext || (window as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Context) return Promise.resolve(NO_PEAKS);
  const context = new Context();
  return fetch(src)
    .then((response) => response.arrayBuffer())
    .then((bytes) => context.decodeAudioData(bytes))
    .then((buffer) => ({ peaks: peaksOf(buffer.getChannelData(0), bars), seconds: buffer.duration }))
    .finally(() => context.close && context.close());
}

// `{peaks, seconds}` of a track, null until read; `peaks` is empty when it cannot be read.
export function usePeaks(src: string, bars: number): Peaks | null {
  const [found, setFound] = useState<Peaks | null>(null);
  useEffect(() => {
    let isAlive = true;
    setFound(null);
    (askPeaks(src, bars) || decodePeaks(src, bars))
      .then((peaks) => isAlive && setFound(peaks))
      .catch(() => isAlive && setFound(NO_PEAKS));
    return () => { isAlive = false; };
  }, [src, bars]);
  return found;
}
