"use strict";

// The pack page's third view: what the atlas will carry for each frame -- where it sits on the
// sheet, and the pivot, boxes and points set in edit (anchors.py). Read from the layout, so it
// is what a save writes. Props only.

import { html } from "../../../lib/html.js";

// A box as the atlas holds it: `x, y, w, h`, or a shape's name with its box or its corners.
const list = (value) => {
  if (!value) return "none";
  if (Array.isArray(value)) return value.join(", ");
  if (value.points) return `polygon · ${value.points.map((q) => q.join(",")).join(" ")}`;
  return `${value.shape} · ${value.box.join(", ")}`;
};

// How the set's heights drift, in one line: the frames the survey flagged, or nothing.
function driftNote(drift) {
  if (!drift || !drift.off.length) return null;
  const [first] = drift.off;
  if (drift.off.length === 1) {
    const by = Math.abs(first.height - first.median);
    return `frame ${first.index + 1} is ${by} px ${first.height < first.median ? "shorter" : "taller"} than its neighbours`;
  }
  return `${drift.off.length} frames stand off the set's ${drift.median} px`;
}

export function FrameData({ layout, on, name, onTurnOn }) {
  if (!on) {
    return html`<div class="frame-data">
      <p class="panel-hint">frame data is off: the atlas carries only each frame's place on the sheet.</p>
      <button type="button" class="btn tonal small" onClick=${onTurnOn}>write frame data</button>
    </div>`;
  }
  const note = driftNote(layout.drift);
  return html`<div class="frame-data">
    <div class="frame-data-head">
      <span class="size-chip">${name}.json</span>
      <span class="panel-hint">written next to the png · each frame's anchors sit under its <code>data</code></span>
      ${note && html`<span class="size-chip warn grow-end" title="the character's height, frame to frame">${note}</span>`}
    </div>
    <table class="data-table" aria-label="frame data">
      <thead><tr><th>sprite</th><th>rect</th><th>pivot</th><th>hurtbox</th><th>hitbox</th><th>points</th></tr></thead>
      <tbody>
        ${layout.frames.map((f) => {
          const data = f.data || {};
          return html`<tr key=${f.index}>
            <td>${f.name}</td>
            <td>${f.x}, ${f.y}, ${f.w}, ${f.h}</td>
            <td>${list(data.pivot)}</td>
            <td>${list(data.hurtbox)}</td>
            <td class=${data.hitbox ? "" : "none"}>${list(data.hitbox)}</td>
            <td class=${data.points ? "" : "none"}>${data.points ? Object.keys(data.points).join(", ") : "none"}</td>
          </tr>`;
        })}
      </tbody>
    </table>
    <p class="panel-hint">Pivots and boxes are in each frame's own pixels, before any trim (take away <code>source.offset</code> to
      find one inside the sheet's rect). A frame with no anchors takes the first that has some; a set with none gets a pivot at
      the bottom centre.</p>
  </div>`;
}
