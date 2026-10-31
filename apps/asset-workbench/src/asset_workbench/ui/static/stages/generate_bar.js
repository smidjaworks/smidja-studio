"use strict";

// The bar pinned under the generate step: what pressing render will cost, and the
// one thing standing in the way when it cannot be pressed. Counts use the pipeline's
// own word -- images, clips or tracks (`unit`, [one, many]) -- so a video pipeline's
// button says "render 8 clips".

import { html } from "../lib/html.js";
import { plural } from "../lib/format.js";
import { IconAlert, IconArrowUp, IconCheck } from "../ui/icons.js";
import { ComfyOffline } from "../shared/comfy_status.js";

const IMAGES = ["image", "images"];
const count = (n, unit) => `${n} ${unit[n === 1 ? 0 : 1]}`;

// The sum the bar shows, and a time guess from how long earlier renders took.
export function costLine(prompts, per, seconds, unit = IMAGES) {
  const total = prompts * per;
  const line = `${plural(prompts, "prompt")} × ${count(per, unit)} = ${plural(total, "render")}`;
  if (!seconds || !total) return { line, note: "", total };
  const guess = total * seconds;
  const span = guess < 90 ? `${Math.max(1, Math.round(guess))} s` : `${Math.round(guess / 60)} min`;
  return { line, note: `about ${span}, from the last ${unit[1]}' ${Math.round(seconds)} s each`, total };
}

// While a render runs the button stays live: another press waits its turn. While ComfyUI does
// not answer, a warning line sits on top of the bar; the button stays live and the server says why.
// `each` says how long one clip is, for a video pipeline whose graph says so.
// The blocker is a warn pill; with `onBlocker` it is a button (↑) that takes the person to what
// is in the way (the slot a render waits on).
export function RenderBar({ prompts, per, seconds, blocker, rendering, waiting = 0, unit = IMAGES, each = "", onRender, onBlocker = null }) {
  const { line, note, total } = costLine(prompts, per, seconds, unit);
  return html`<div class="render-bar" role="region" aria-label="render">
    <${ComfyOffline} />
    <div class="render-cost">
      <span class="render-line">${line}${each ? ` · ${each}` : ""}</span>
      ${note && html`<span class="hint">${note}</span>`}
    </div>
    <span class="grow"></span>
    ${!rendering && (blocker
      ? onBlocker
        ? html`<button type="button" class="render-state blocked render-blocker" title="show what is in the way"
            onClick=${onBlocker}><${IconAlert} size="md" /> ${blocker} <${IconArrowUp} size="sm" /></button>`
        : html`<span class="render-state blocked render-blocker"><${IconAlert} size="md" /> ${blocker}</span>`
      : html`<span class="render-state ready"><${IconCheck} size="lg" /> ready</span>`)}
    ${!blocker && rendering && html`<span class="render-state ready"><${IconCheck} size="lg" />
      rendering${waiting ? `, ${waiting} waiting` : ""}</span>`}
    <button class="btn filled" disabled=${!!blocker} onClick=${onRender}>
      ${rendering ? `queue ${count(total, unit)}` : `render ${count(total, unit)}`}</button>
  </div>`;
}
