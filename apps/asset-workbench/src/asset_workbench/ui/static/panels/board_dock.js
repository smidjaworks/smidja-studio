"use strict";

// The board's dock (board add canvas 2026-10-26, D): one bar floating at the canvas' foot with what
// can be put on the board (each kind's adds, board_kinds.js), "from a sentence…", then the zoom.
// The empty board's buttons are the same adds (AddButtons).

import { html } from "../lib/html.js";
import { IconSparkles, IconZoomIn, IconZoomOut } from "../ui/icons.js";
import { ADDS } from "./board_kinds.js";

const tip = (a) => a.desc + (a.key ? ` · ${a.key}` : "");

// onAdd(id) puts an add in the middle of the view; onSentence opens the sentence dialog.
export function BoardDock({ onAdd, onSentence, zoom, onZoom, onFit, canFit }) {
  return html`<div class="bd-dock">
    <div class="bd-dock-adds" role="toolbar" aria-label="add to the board">
      ${ADDS.map((a) => html`<button key=${a.id} type="button" class="bd-tool" title=${tip(a)} onClick=${() => onAdd(a.id)}>
        <${a.icon} size="md" />${a.label}</button>`)}
      <span class="bd-dock-rule"></span>
      <button type="button" class="bd-tool" title="the writer turns one line into a few notes and a palette" onClick=${onSentence}>
        <${IconSparkles} size="md" />from a sentence…</button>
    </div>
    <span class="bd-dock-rule"></span>
    <div class="bd-dock-zoom" role="group" aria-label="zoom">
      <button type="button" class="bd-tool icon" aria-label="zoom out" title="zoom out" onClick=${() => onZoom(1 / 1.25)}><${IconZoomOut} size="md" /></button>
      <span class="mono">${Math.round(zoom * 100)}%</span>
      <button type="button" class="bd-tool icon" aria-label="zoom in" title="zoom in" onClick=${() => onZoom(1.25)}><${IconZoomIn} size="md" /></button>
      <button type="button" class="bd-tool" title="fit the board · F" disabled=${!canFit} onClick=${onFit}>fit</button>
    </div>
  </div>`;
}

// The empty board's buttons: the dock's adds, then "start from a sentence…" as the one filled button.
export function AddButtons({ onAdd, onSentence }) {
  return html`<span class="bd-empty-actions">
    ${ADDS.map((a) => html`<button key=${a.id} type="button" class="btn tonal" title=${tip(a)} onClick=${() => onAdd(a.id)}>
      <${a.icon} size="md" />${a.label}</button>`)}
    <button type="button" class="btn filled" onClick=${onSentence}><${IconSparkles} size="md" />start from a sentence…</button>
  </span>`;
}
