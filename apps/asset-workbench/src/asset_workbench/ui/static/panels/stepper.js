"use strict";

// One half of the chain, the steps of the place shown, as numbered steps joined by hairlines:
// the current one filled, a step that has left evidence ticked, the rest numbers. `steps` are the
// half's (app.js STEPS), `place` the place that holds them, named at the start. `disabled`
// names steps that cannot be visited yet. Generate ends on a hand-off to compose (`handoff`:
// what waits there), so the two places still read as one chain.

import { html } from "../lib/html.js";
import { IconCheck, IconLayers } from "../ui/icons.js";
import { t, tw } from "../lib/i18n.js";

export function Stepper({ half, place, steps, active, done, disabled, onStep, why, notes = {}, attention = new Set(), handoff = null }) {
  return html`<nav class="stepper" aria-label=${t("stages")}>
    <span class=${"step-group " + half}><i></i>${tw(place)}</span>
    ${steps.map(
      (s, i) => html`<div class="step-slot" key=${s.id}>
        <button class=${"step" + (s.id === active ? " on" : "") + (done.has(s.id) ? " done" : "") + (attention.has(s.id) ? " attention" : "")}
          aria-current=${s.id === active ? "step" : undefined}
          title=${disabled.has(s.id) ? (why && why[s.id]) || "" : ""}
          disabled=${disabled.has(s.id)} onClick=${() => onStep(s.id)}>
          <span class="step-dot">
            ${attention.has(s.id) ? "!" : done.has(s.id) && s.id !== active ? html`<${IconCheck} size="sm" />` : i + 1}
          </span>
          <span class="step-text">
            <span class="step-name">${tw(s.name)}</span>
            ${notes[s.id] && html`<span class="step-note">${notes[s.id]}</span>`}
          </span>
        </button>
        ${i < steps.length - 1 && html`<span class="step-link"></span>`}
      </div>`
    )}
    ${handoff && html`<span class="step-link handoff-link"></span>
      <button class="step-handoff" title=${t("go on to compose")} onClick=${handoff.onClick}>
        <${IconLayers} size="md" />
        <span class="step-text">
          <span class="step-name">${t("on to compose")}</span>
          <span class="step-note">${handoff.note}</span>
        </span>
      </button>`}
  </nav>`;
}
