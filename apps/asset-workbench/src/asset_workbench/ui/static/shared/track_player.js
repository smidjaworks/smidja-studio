"use strict";

// Playing a track. The waveform is drawn by the page in the theme's colours from the track's
// peaks (`GET /generate/peaks/{id}`, `/library/peaks/{id}`; a file with no such route is decoded
// in the browser instead): the part heard in the accent, the rest in a quiet grey.
//
// `TrackTile` is a track's tile in the gallery: its waveform, its length, sung or instrumental,
// a play button on hover and, while it plays, the part heard lit and a bar along its foot.
// `TrackStage` is the viewer's: the player (waveform as the seek bar, play, time, loop, speed,
// mute) and, for a sung track, the song under it (caption, sections, lyrics).
// One track plays at a time, wherever it was started; loop, speed and mute are remembered.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { usePref } from "../lib/prefs.js";
import { copyText } from "../lib/download.js";
import { IconCopy, IconMute, IconPause, IconPlay, IconRepeat, IconVolume } from "../ui/icons.js";
import { blocksOf, isSung, sectionsOf, sungLines } from "./song.js";
import { usePlayerKeys } from "./player_keys.js";
import { defineKeys, handle } from "../lib/keymap.js";
import { defineKnobs, knob } from "../lib/knobs.js";

// A track's own keys, in the players scope: the waveform's arrows seek (its own, fixed).
defineKeys("players", {
  seek: { keys: ["arrowleft", "arrowright"], label: "seek", fixed: true },
});
defineKnobs("players", {
  seek: { default: 5, label: "seek", hint: "how far the arrows move a track", kind: "number", min: 1, max: 60, step: 1, unit: "s" },
});
import { clamp, playText } from "../lib/format.js";
import { along } from "./clip_player.js";
import * as api from "../lib/api.js";

let playing = null;
// Each tile's play toggle by render id, so the gallery's `p` plays the track under its cursor.
const toggles = new Map();

export const toggleTrack = (id) => {
  const toggle = toggles.get(id);
  if (toggle) toggle();
  return !!toggle;
};

// Starts this <audio>, stopping whatever else was playing.
function playOnly(audio) {
  if (playing && playing !== audio) playing.pause();
  playing = audio;
  return audio.play();
}


const SPEEDS = [1, 1.25, 1.5, 0.75];

// An <audio> element's state, and what the person set for every track (loop, speed, mute).
function useAudio(ref) {
  const [state, setState] = useState({ on: false, at: 0, length: NaN });
  const [loop, setLoop] = usePref("track.loop", false, { valid: (v) => typeof v === "boolean" });
  const [speed, setSpeed] = usePref("track.speed", 1, { valid: (v) => SPEEDS.includes(v) });
  const [muted, setMuted] = usePref("track.muted", false, { valid: (v) => typeof v === "boolean" });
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
  useEffect(() => {
    const audio = ref.current;
    if (!audio) return;
    audio.loop = loop;
    audio.playbackRate = speed;
    audio.muted = muted;
  }, [loop, speed, muted]);
  const toggle = () => {
    const audio = ref.current;
    if (!audio) return;
    if (audio.paused) playOnly(audio).catch(() => {});
    else audio.pause();
  };
  const seekTo = (fraction) => {
    const audio = ref.current;
    if (audio && audio.duration > 0) audio.currentTime = clamp(fraction, 0, 1) * audio.duration;
  };
  const nudge = (seconds) => {
    const audio = ref.current;
    if (audio && audio.duration > 0) audio.currentTime = clamp(audio.currentTime + seconds, 0, audio.duration);
  };
  const nextSpeed = () => setSpeed(SPEEDS[(SPEEDS.indexOf(speed) + 1) % SPEEDS.length]);
  return { state, toggle, seekTo, nudge, loop, setLoop, speed, nextSpeed, muted, setMuted };
}

// The peaks of a render's or a library entry's file, asked of the server; null for a file served
// from elsewhere, which the page decodes itself.
const askPeaks = (src, bars) => {
  const m = /^\/(generate|library)\/image\/([^/?#]+)/.exec(src || "");
  return m ? api[m[1]].peaks(m[2], bars) : null;
};

// `{peaks, seconds}` of a track, null until read; `peaks` is empty when it cannot be read.
function usePeaks(src, bars) {
  const [found, setFound] = useState(null);
  useEffect(() => {
    let alive = true;
    setFound(null);
    const done = (value) => alive && setFound(value);
    const asked = askPeaks(src, bars);
    if (asked) {
      asked.then(done).catch(() => done({ peaks: [], seconds: NaN }));
      return () => { alive = false; };
    }
    const Context = window.AudioContext || window.webkitAudioContext;
    if (!Context) { done({ peaks: [], seconds: NaN }); return () => { alive = false; }; }
    const context = new Context();
    fetch(src)
      .then((r) => r.arrayBuffer())
      .then((bytes) => context.decodeAudioData(bytes))
      .then((buffer) => {
        const data = buffer.getChannelData(0);
        const step = Math.max(1, Math.floor(data.length / bars));
        const out = [];
        for (let i = 0; i < bars; i++) {
          let high = 0;
          for (let j = i * step, end = Math.min(data.length, j + step); j < end; j += 8) high = Math.max(high, Math.abs(data[j]));
          out.push(high);
        }
        const loudest = Math.max(...out) || 1;
        done({ peaks: out.map((v) => v / loudest), seconds: buffer.duration });
      })
      .catch(() => done({ peaks: [], seconds: NaN }))
      .finally(() => context.close && context.close());
    return () => { alive = false; };
  }, [src, bars]);
  return found;
}

// The bars, mirrored about the middle; those before `done` (0 to 1) are the part heard.
function Bars({ peaks, bars, done = 0, lit = false }) {
  const values = peaks && peaks.length ? peaks : Array.from({ length: bars }, () => 0.04);
  const n = values.length;
  return html`<svg class=${"wave-bars" + (lit ? " lit" : "")} viewBox=${`0 0 ${n} 100`} preserveAspectRatio="none" aria-hidden="true">
    ${values.map((v, i) => {
      const h = Math.max(2, v * 92);
      return html`<rect key=${i} class=${(i + 0.5) / n <= done ? "played" : ""} x=${i + 0.18} width="0.64" y=${50 - h / 2} height=${h} rx="0.3" />`;
    })}
  </svg>`;
}

// Where along an element a pointer is, 0 to 1.
// A track's tile in the gallery. Its buttons stop the click there, so playing a track neither
// selects nor opens its tile; while it plays, clicking the waveform seeks.
export function TrackTile({ id, src, lyrics, label }) {
  const audio = useRef(null);
  const p = useAudio(audio);
  const found = usePeaks(src, 48);
  const { state } = p;
  const heard = state.at > 0 || state.on;
  const done = heard && state.length > 0 ? state.at / state.length : 0;
  const length = state.length > 0 ? state.length : found && found.seconds;
  useEffect(() => {
    toggles.set(id, p.toggle);
    return () => { if (toggles.get(id) === p.toggle) toggles.delete(id); };
  });
  const stop = (e) => e.stopPropagation();
  const sung = isSung(lyrics);
  return html`<div class=${"track-tile" + (state.on ? " on" : "") + (heard ? " heard" : "")}>
    <audio ref=${audio} src=${src} preload="none"></audio>
    <div class="track-tile-wave" onClick=${heard ? (e) => { stop(e); p.seekTo(along(e)); } : undefined}>
      <${Bars} peaks=${found && found.peaks} bars=${48} done=${done} lit=${heard} />
    </div>
    <span class="track-len">${playText(length)}</span>
    <span class="track-sung" title=${sung ? `${sungLines(lyrics)} lines sung` : "nothing sung"}>${sung ? "sung" : "instrumental"}</span>
    ${heard
      ? html`<span class="track-pill" onClick=${stop} onDblClick=${stop}>
          <button type="button" class="track-btn small" aria-label=${state.on ? `pause ${label}` : `play ${label}`}
            onClick=${p.toggle}>${state.on ? html`<${IconPause} size="xs" />` : html`<${IconPlay} size="xs" />`}</button>
          <span class="track-time">${playText(state.at)}</span>
        </span>
        <span class="track-foot"><span style=${`width: ${done * 100}%`}></span></span>`
      : html`<button type="button" class="track-btn big" aria-label=${`play ${label}`} title="play here (p)"
          onClick=${(e) => { stop(e); p.toggle(); }} onDblClick=${stop}><${IconPlay} size="xl" /></button>`}
  </div>`;
}

// The viewer's player and, for a sung track, the song under it.
export function TrackStage({ item, src, song = true }) {
  const audio = useRef(null);
  const p = useAudio(audio);
  const found = usePeaks(src, 200);
  const { state } = p;
  const done = state.length > 0 ? state.at / state.length : 0;
  const [hover, setHover] = useState(null);
  const keys = (e) => {
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      e.preventDefault();
      e.stopPropagation();
      p.nudge((e.key === "ArrowLeft" ? -1 : 1) * knob("players", "seek"));
    }
  };
  usePlayerKeys(handle("players", {
    play: (event) => { event.preventDefault(); p.toggle(); },
    loop: () => p.setLoop(!p.loop),
  }));
  const sung = isSung(item.lyrics);
  const copy = (text) => copyText(text);
  return html`<div class="track-stage" onClick=${(e) => e.stopPropagation()}>
    <section class="track-player" aria-label="track player">
      <audio ref=${audio} src=${src} preload="metadata" aria-label=${item.prompt || "an audio track"}></audio>
      <div class="track-wave" role="slider" tabindex="0" aria-label="position in the track"
        aria-valuemin="0" aria-valuemax=${Math.round(state.length) || 0} aria-valuenow=${Math.round(state.at)}
        aria-valuetext=${`${playText(state.at)} of ${playText(state.length)}`}
        onPointerDown=${(e) => { e.currentTarget.setPointerCapture(e.pointerId); p.seekTo(along(e)); }}
        onPointerMove=${(e) => { setHover(along(e)); if (e.buttons & 1) p.seekTo(along(e)); }}
        onPointerLeave=${() => setHover(null)} onKeyDown=${keys}>
        <${Bars} peaks=${found && found.peaks} bars=${200} done=${done} lit=${true} />
        <span class="track-head" style=${`left: ${done * 100}%`}></span>
        ${hover != null && state.length > 0 && html`<span class="track-hover" style=${`left: ${hover * 100}%`}>
          <span>${playText(hover * state.length)}</span></span>`}
      </div>
      <div class="track-controls">
        <button type="button" class="track-btn big" aria-label=${state.on ? "pause" : "play"} title=${state.on ? "pause" : "play"}
          onClick=${p.toggle}>${state.on ? html`<${IconPause} size="lg" />` : html`<${IconPlay} size="lg" />`}</button>
        <span class="track-time">${playText(state.at)} / ${playText(state.length > 0 ? state.length : found && found.seconds)}</span>
        <span class="grow"></span>
        <button type="button" class=${"icon-btn" + (p.loop ? " on" : "")} aria-pressed=${p.loop} aria-label="loop"
          title="loop" onClick=${() => p.setLoop(!p.loop)}><${IconRepeat} size="md" /></button>
        <button type="button" class="btn text small track-speed" title="playback speed" onClick=${p.nextSpeed}>${p.speed}×</button>
        <button type="button" class=${"icon-btn" + (p.muted ? " on" : "")} aria-pressed=${p.muted} aria-label="mute"
          title=${p.muted ? "unmute" : "mute"} onClick=${() => p.setMuted(!p.muted)}>
          ${p.muted ? html`<${IconMute} size="md" />` : html`<${IconVolume} size="md" />`}</button>
      </div>
    </section>
    ${song && html`<section class="track-song" aria-label="the song">
      <div class="track-song-about">
        <div class="track-song-head"><span class="lbx-label">caption</span>
          ${item.prompt && html`<button type="button" class="btn text small" onClick=${() => copy(item.prompt)}><${IconCopy} size="sm" /> copy</button>`}</div>
        <p class="track-caption">${item.prompt || "not recorded"}</p>
        ${sung
          ? html`<div class="song-line">
              ${sectionsOf(item.lyrics).map((s, i) => html`<span class="song-sec" key=${i}>${s}</span>`)}
              <span class="hint">${sungLines(item.lyrics)} lines sung</span></div>`
          : html`<p class="track-instrumental">instrumental: nothing is sung</p>`}
      </div>
      ${sung && html`<div class="track-lyrics">
        <div class="track-song-head"><span class="lbx-label">lyrics</span>
          <button type="button" class="btn text small" onClick=${() => copy(item.lyrics)}><${IconCopy} size="sm" /> copy</button></div>
        <div class="track-lyrics-text">
          ${blocksOf(item.lyrics).map((b, i) => html`<div class="track-block" key=${i}>
            ${b.tag && html`<span class="track-tag">[${b.tag}]</span>`}
            ${b.lines.map((l, j) => html`<span key=${j}>${l}</span>`)}
          </div>`)}
        </div>
      </div>`}
    </section>`}
  </div>`;
}

// A track where only its picture is wanted (a strip of takes, a picker's tile, a render list's
// square): its waveform in the theme's colours, still; nothing plays.
export function TrackWave({ src, className = "", title }) {
  const found = usePeaks(src, 32);
  return html`<span class=${"thumb-wave" + (className ? " " + className : "")} title=${title} aria-hidden="true">
    <${Bars} peaks=${found && found.peaks} bars=${32} /></span>`;
}

// A track anywhere else a render is shown at size (compare, assign): the player alone.
export function TrackPlayer({ src, label }) {
  return html`<${TrackStage} item=${{ prompt: label }} src=${src} song=${false} />`;
}
