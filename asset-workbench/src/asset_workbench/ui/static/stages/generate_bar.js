"use strict";

// The bar pinned under the generate step: what pressing render will cost, and the
// one thing standing in the way when it cannot be pressed.

import { html } from "../lib/html.js";
import { IconAlert, IconCheck } from "../ui/icons.js";

const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

// The sum the bar shows, and a time guess from how long earlier images took.
export function costLine(prompts, per, seconds) {
  const total = prompts * per;
  const line = `${plural(prompts, "prompt")} × ${plural(per, "image")} = ${plural(total, "render")}`;
  if (!seconds || !total) return { line, note: "", total };
  const guess = total * seconds;
  const span = guess < 90 ? `${Math.max(1, Math.round(guess))} s` : `${Math.round(guess / 60)} min`;
  return { line, note: `about ${span}, from the last images' ${Math.round(seconds)} s each`, total };
}

// While a render runs the button stays live: another press waits its turn.
export function RenderBar({ prompts, per, seconds, blocker, rendering, waiting = 0, onRender }) {
  const { line, note, total } = costLine(prompts, per, seconds);
  return html`<div class="render-bar" role="region" aria-label="render">
    <div class="render-cost">
      <span class="render-line">${line}</span>
      ${note && html`<span class="hint">${note}</span>`}
    </div>
    <span class="grow"></span>
    ${!rendering && html`<span class=${"render-state " + (blocker ? "blocked" : "ready")}>
      ${blocker
        ? html`<${IconAlert} size=${16} /> ${blocker}`
        : html`<${IconCheck} size=${16} /> ready`}
    </span>`}
    ${!blocker && rendering && html`<span class="render-state ready"><${IconCheck} size=${16} />
      rendering${waiting ? `, ${waiting} waiting` : ""}</span>`}
    <button class="btn filled" disabled=${!!blocker} onClick=${onRender}>
      ${rendering ? `queue ${plural(total, "image")}` : `render ${plural(total, "image")}`}</button>
  </div>`;
}
