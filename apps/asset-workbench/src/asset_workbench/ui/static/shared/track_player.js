"use strict";

// Playing a track. `TrackPlay` is the play button and length on a track's tile, so a track is
// heard where it lies; `TrackPlayer` is the lightbox's player: the track's waveform, drawn in
// the theme's colours from the decoded audio, is the seek bar, with one play button and the time.
// One track plays at a time, wherever it was started.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconPause, IconPlay } from "../ui/icons.js";

let playing = null;

// Starts this <audio>, stopping whatever else was playing.
function playOnly(audio) {
  if (playing && playing !== audio) playing.pause();
  playing = audio;
  return audio.play();
}

export const clock = (s) => {
  if (!(s >= 0) || !Number.isFinite(s)) return "–:––";
  const whole = Math.floor(s);
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
};

// An <audio> element's state: whether it plays, where it is, how long it is.
function useAudio(ref) {
  const [state, setState] = useState({ on: false, at: 0, length: NaN });
  useEffect(() => {
    const audio = ref.current;
    if (!audio) return undefined;
    const update = () => setState({ on: !audio.paused, at: audio.currentTime, length: audio.duration });
    const events = ["play", "pause", "ended", "timeupdate", "loadedmetadata", "durationchange"];
    events.forEach((e) => audio.addEventListener(e, update));
    return () => {
      events.forEach((e) => audio.removeEventListener(e, update));
      audio.pause();
      if (playing === audio) playing = null;
    };
  }, []);
  const toggle = () => {
    const audio = ref.current;
    if (!audio) return;
    if (audio.paused) playOnly(audio).catch(() => {});
    else audio.pause();
  };
  return [state, toggle];
}

// On a tile: play or pause in place, and the track's length. It stops the click there, so
// playing a track neither selects nor opens its tile.
export function TrackPlay({ src, label }) {
  const audio = useRef(null);
  const [state, toggle] = useAudio(audio);
  const stop = (e) => { e.stopPropagation(); };
  return html`<span class=${"track-play" + (state.on ? " on" : "")} onClick=${stop} onDblClick=${stop}>
    <audio ref=${audio} src=${src} preload="metadata"></audio>
    <button type="button" class="icon-btn" aria-label=${state.on ? `pause ${label}` : `play ${label}`}
      title=${state.on ? "pause" : "play here"} onClick=${toggle}>
      ${state.on ? html`<${IconPause} size=${14} />` : html`<${IconPlay} size=${14} />`}</button>
    <span class="track-time">${state.on || state.at > 0 ? `${clock(state.at)} / ${clock(state.length)}` : clock(state.length)}</span>
  </span>`;
}

const BARS = 160;

// The track's loudness in BARS steps, 0 to 1, from the decoded file; null until it is read.
function usePeaks(src) {
  const [peaks, setPeaks] = useState(null);
  useEffect(() => {
    let alive = true;
    setPeaks(null);
    const Context = window.AudioContext || window.webkitAudioContext;
    if (!Context) return undefined;
    const context = new Context();
    fetch(src)
      .then((r) => r.arrayBuffer())
      .then((bytes) => context.decodeAudioData(bytes))
      .then((buffer) => {
        const data = buffer.getChannelData(0);
        const step = Math.max(1, Math.floor(data.length / BARS));
        const out = [];
        for (let i = 0; i < BARS; i++) {
          let high = 0;
          for (let j = i * step, end = Math.min(data.length, j + step); j < end; j += 8) high = Math.max(high, Math.abs(data[j]));
          out.push(high);
        }
        const loudest = Math.max(...out) || 1;
        if (alive) setPeaks(out.map((v) => v / loudest));
      })
      .catch(() => alive && setPeaks([]))
      .finally(() => context.close && context.close());
    return () => { alive = false; };
  }, [src]);
  return peaks;
}

// The lightbox's player. Click or drag on the waveform to seek; space is the lightbox's.
export function TrackPlayer({ src, label }) {
  const audio = useRef(null);
  const [state, toggle] = useAudio(audio);
  const peaks = usePeaks(src);
  const done = state.length > 0 ? state.at / state.length : 0;
  const seek = (e) => {
    const el = audio.current;
    if (!el || !(el.duration > 0)) return;
    const box = e.currentTarget.getBoundingClientRect();
    el.currentTime = Math.min(1, Math.max(0, (e.clientX - box.left) / box.width)) * el.duration;
  };
  const keys = (e) => {
    const el = audio.current;
    if (!el || !(el.duration > 0)) return;
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      e.preventDefault();
      e.stopPropagation();
      el.currentTime = Math.min(el.duration, Math.max(0, el.currentTime + (e.key === "ArrowLeft" ? -5 : 5)));
    }
  };
  const bars = peaks && peaks.length ? peaks : Array.from({ length: BARS }, () => 0.04);
  return html`<div class=${"track-player" + (state.on ? " on" : "")} onClick=${(e) => e.stopPropagation()}>
    <audio ref=${audio} src=${src} preload="metadata" aria-label=${label}></audio>
    <div class="track-wave" role="slider" tabindex="0" aria-label="position in the track"
      aria-valuemin="0" aria-valuemax=${Math.round(state.length) || 0} aria-valuenow=${Math.round(state.at)}
      aria-valuetext=${`${clock(state.at)} of ${clock(state.length)}`}
      onPointerDown=${(e) => { e.currentTarget.setPointerCapture(e.pointerId); seek(e); }}
      onPointerMove=${(e) => e.buttons & 1 && seek(e)} onKeyDown=${keys}>
      <svg viewBox=${`0 0 ${BARS} 100`} preserveAspectRatio="none" aria-hidden="true">
        ${bars.map((v, i) => {
          const h = Math.max(2, v * 92);
          return html`<rect key=${i} class=${i / BARS < done ? "played" : ""} x=${i + 0.18} width="0.64" y=${50 - h / 2} height=${h} rx="0.3" />`;
        })}
      </svg>
      <span class="track-head" style=${`left: ${done * 100}%`}></span>
    </div>
    <div class="track-controls">
      <button type="button" class="icon-btn" aria-label=${state.on ? "pause" : "play"} title=${state.on ? "pause" : "play"}
        onClick=${toggle}>${state.on ? html`<${IconPause} size=${16} />` : html`<${IconPlay} size=${16} />`}</button>
      <span class="track-time">${clock(state.at)} / ${clock(state.length)}</span>
    </div>
  </div>`;
}
