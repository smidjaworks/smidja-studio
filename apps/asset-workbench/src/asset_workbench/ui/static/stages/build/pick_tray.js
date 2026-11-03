"use strict";

// The tray along pick's foot: the picks as they will be saved (frame order,
// which is the order the animation plays them), played as a loop, and the save
// that ends the stage. A pick clicked here is found in the grid; its × unpicks it.

import { useEffect } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { IconPause, IconPlay, IconX } from "../../ui/icons.js";
import * as api from "./api.js";
import { usePlayer } from "../../lib/player.js";
import { plural } from "../../lib/format.js";

const FPS = 8;
// The tray stays one line: past this many picks the rest are counted, not drawn.
const SHOWN = 24;


// `picks` are frame indices, sorted; `frames` the measured frames, for names; `drifts` a
// pick's size drift as text ({index: "−31%"}) for the ones that are off size.
export function PicksTray({ picks, frames, revision, onFind, onUnpick, onSave, saveLabel, saveTitle, next, drifts = {} }) {
  // Steps through the picks at FPS; the frame shown is an index into `picks`, back to the first
  // whenever the picks change or it is paused or played.
  const player = usePlayer(picks.length, () => 1000 / FPS);
  const { playing, setPlaying } = player;
  useEffect(() => { player.setAt(0); }, [picks.length, playing]);
  const at = Math.min(player.at, Math.max(0, picks.length - 1));
  const shown = picks.slice(0, SHOWN);
  const name = (i) => (frames[i] ? frames[i].name : `frame ${i + 1}`);

  return html`<div class="picks-tray" role="region" aria-label="your picks">
    <div class="picks-main">
      <div class="picks-head">
        <span class="picks-label">your picks, in order</span>
        <span class="count">${picks.length
          ? `${plural(picks.length, "frame")} · click one to find it in the grid`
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
            onClick=${() => onUnpick(i)}><${IconX} size="xs" /></button>
        </div>`)}
        ${picks.length > SHOWN && html`<span class="count">+${picks.length - SHOWN} more</span>`}
      </div>
    </div>
    <button type="button" class="picks-play" disabled=${!picks.length}
      aria-label=${playing ? "pause the picks" : "play the picks"} aria-pressed=${playing}
      title=${playing ? "pause" : "play"} onClick=${() => setPlaying(!playing)}>
      ${picks.length
        ? html`<img draggable="false" alt="the picks played as a loop" src=${api.pick.thumbUrl(picks[at], 240, revision)} />`
        : html`<span class="picks-empty empty-slot"><${IconPlay} size="lg" /></span>`}
      <span class="picks-play-label">${playing ? html`<${IconPause} size="sm" />` : html`<${IconPlay} size="sm" />`} ${FPS} fps</span>
    </button>
    <div class="picks-save">
      <button class="btn filled" disabled=${!picks.length} onClick=${onSave} title=${saveTitle}>${saveLabel}</button>
      ${next && html`<span class="count">${next}</span>`}
    </div>
  </div>`;
}
