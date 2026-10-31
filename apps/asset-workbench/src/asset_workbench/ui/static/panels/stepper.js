"use strict";

// One half of the chain, the steps of the place shown, as numbered steps joined by hairlines:
// the current one filled, a step that has left evidence ticked, the rest numbers. `steps` are the
// half's (app.js STEPS), `place` the place that holds them, named at the start. `disabled`
// names steps that cannot be visited yet. Generate ends on a hand-off (`handoff`: its `label`,
// `title` and `note`, what waits there): the renders to review in the assets place.

import { html } from "../lib/html.js";
import { IconArrowRight, IconCheck, IconGrid } from "../ui/icons.js";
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
      <button class="step-handoff" title=${handoff.title} onClick=${handoff.onClick}>
        <${IconGrid} size="md" />
        <span class="step-text">
          <span class="step-name">${handoff.label} <${IconArrowRight} size="xs" /></span>
          <span class="step-note">${handoff.note}</span>
        </span>
      </button>`}
  </nav>`;
}
