"use strict";

// The tray along pick's foot: the picks as they will be saved (frame order,
// which is the order the animation plays them), played as a loop, and the save
// that ends the stage. A pick clicked here is found in the grid; its × unpicks it.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../html.js";
import * as api from "../api.js";

const FPS = 8;
// The tray stays one line: past this many picks the rest are counted, not drawn.
const SHOWN = 24;

// Steps through the picks at FPS while playing; the frame shown is an index into `picks`.
function useLoop(length, playing) {
  const [at, setAt] = useState(0);
  useEffect(() => {
    setAt(0);
    if (!playing || length < 2) return undefined;
    const timer = setInterval(() => setAt((now) => (now + 1) % length), 1000 / FPS);
    return () => clearInterval(timer);
  }, [length, playing]);
  return Math.min(at, Math.max(0, length - 1));
}

// `picks` are frame indices, sorted; `frames` the measured frames, for names; `drifts` a
// pick's size drift as text ({index: "−31%"}) for the ones that are off size.
export function PicksTray({ picks, frames, revision, onFind, onUnpick, onSave, saveLabel, saveTitle, next, drifts = {} }) {
  const [playing, setPlaying] = useState(true);
  const at = useLoop(picks.length, playing);
  const shown = picks.slice(0, SHOWN);
  const name = (i) => (frames[i] ? frames[i].name : `frame ${i + 1}`);

  return html`<div class="picks-tray" role="region" aria-label="your picks">
    <div class="picks-main">
      <div class="picks-head">
        <span class="picks-label">your picks, in order</span>
        <span class="count">${picks.length
          ? `${picks.length} frame${picks.length === 1 ? "" : "s"} · click one to find it in the grid`
          : "nothing picked yet: click frames in the grid"}</span>
      </div>
      <div class="picks-strip">
        ${shown.map((i) => html`<div class="pick-chip" key=${i}>
          <button type="button" class="pick-thumb" title=${`${name(i)}: find it in the grid`}
            aria-label=${`find frame ${i + 1}`} onClick=${() => onFind(i)}>
            <img draggable="false" alt=${name(i)} src=${api.pick.thumbUrl(i, 192, revision)} />
            <span class="pick-num">${i + 1}</span>
            ${drifts[i] && html`<span class="size-chip warn pick-drift" title="off the picks' median height">${drifts[i]}</span>`}
          </button>
          <button type="button" class="pick-drop" title="unpick it" aria-label=${`unpick frame ${i + 1}`}
            onClick=${() => onUnpick(i)}>×</button>
        </div>`)}
        ${picks.length > SHOWN && html`<span class="count">+${picks.length - SHOWN} more</span>`}
      </div>
    </div>
    <button type="button" class="picks-play" disabled=${!picks.length}
      aria-label=${playing ? "pause the picks" : "play the picks"} aria-pressed=${playing}
      title=${playing ? "pause" : "play"} onClick=${() => setPlaying(!playing)}>
      ${picks.length
        ? html`<img draggable="false" alt="the picks played as a loop" src=${api.pick.thumbUrl(picks[at], 240, revision)} />`
        : html`<span class="picks-empty"></span>`}
      <span class="picks-play-label">${playing ? "❚❚" : "▶"} ${FPS} fps</span>
    </button>
    <div class="picks-save">
      <button class="btn filled" disabled=${!picks.length} onClick=${onSave} title=${saveTitle}>${saveLabel}</button>
      ${next && html`<span class="count">${next}</span>`}
    </div>
  </div>`;
}
