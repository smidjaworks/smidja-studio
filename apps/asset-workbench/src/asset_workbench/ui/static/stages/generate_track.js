"use strict";

// The track's own knobs in generate's how card, for a music pipeline (MiniMax Music 3): how
// long a song may run, and whether its audio is decoded in tiles. Both come from where the
// graph holds them (GET /generate/knobs, under `track`) and go back as overrides on those nodes.
//
// The length is a cap: the model's encoder decides each song's own length from its lyrics and
// may end it sooner, so "fit the lyrics" is the cap at its highest, and a chip a shorter one.

import { html } from "../lib/html.js";
import { Segmented, Switch } from "../ui/toggles.js";
import { NumberField } from "../ui/fields.js";

// The chips besides "fit the lyrics", in seconds.
const LENGTHS = [30, 60, 120];
const FIT = "fit";

const num = (text) => (String(text).trim() === "" ? null : Number(text));

// What the card starts on: what the last render here used (its overrides), else the graph's.
export function trackValues(track, overrides) {
  const saved = (k, widget) => (k && overrides && overrides[k.node] && overrides[k.node][widget]);
  const values = {};
  if (track.length) values.length = String(saved(track.length, track.length.widget) ?? track.length.value);
  if (track.tiled) {
    const was = saved(track.tiled, track.tiled.widget);
    values.tiled = was == null ? track.tiled.value : was === track.tiled.on;
  }
  return values;
}

// The knobs as overrides on their nodes: `{node: {widget: value}}`.
export function trackOverrides(track, values) {
  const out = {};
  const put = (node, widget, value) => { (out[node] ||= {})[widget] = value; };
  if (!track) return out;
  const seconds = num(values.length);
  if (track.length && seconds > 0) put(track.length.node, track.length.widget, Math.min(seconds, track.length.max));
  if (track.tiled && typeof values.tiled === "boolean") {
    put(track.tiled.node, track.tiled.widget, values.tiled ? track.tiled.on : !track.tiled.on);
  }
  return out;
}

// What the render bar says one track will be.
export function trackEach(track, values) {
  const seconds = track && track.length ? num(values.length) : null;
  if (!(seconds > 0)) return "";
  return seconds >= track.length.max ? "as long as each song's lyrics" : `≤ ${seconds} s each`;
}

const minutes = (s) => (s % 60 === 0 && s >= 60 ? `${s / 60} min` : `${s} s`);

export function TrackKnobs({ track, values, onChange, disabled }) {
  const set = (key, value) => onChange({ ...values, [key]: value });
  const length = track.length;
  const seconds = num(values.length);
  const chosen = length && seconds >= length.max ? FIT : LENGTHS.includes(seconds) ? seconds : null;
  return html`<div class="clip-knobs track-knobs" role="group" aria-label="the track">
    ${length && html`
      <div class="knob wide">
        <span class="knob-label">length</span>
        <${Segmented} label="length" value=${chosen} disabled=${disabled}
          options=${[[FIT, "fit the lyrics"], ...LENGTHS.map((s) => [s, minutes(s)])]}
          onChange=${(v) => set("length", String(v === FIT ? length.max : v))} />
      </div>
      <${NumberField} label="cap" min="1" max=${length.max} step="1" unit="s" value=${values.length} disabled=${disabled}
        onInput=${(e) => set("length", e.currentTarget.value)} />
      <div class="knob-readout wide">
        <span class="hint">${chosen === FIT
          ? "each song ends when its lyrics run out; an instrumental one may run to the cap"
          : "the song ends at the cap, or sooner when its lyrics run out; longer takes more time and memory"}
          · ${length.source}</span>
      </div>`}
    ${track.tiled && html`<div class="knob-readout wide">
      <${Switch} label="tiled decode" checked=${values.tiled} ariaLabel="tiled decode"
        title="decode the audio in overlapping tiles: much less memory for a long song, a small risk of seams"
        onChange=${(e) => set("tiled", e.currentTarget.checked)} />
      <span class="hint">less memory for long songs · ${track.tiled.source}</span>
    </div>`}
  </div>`;
}
