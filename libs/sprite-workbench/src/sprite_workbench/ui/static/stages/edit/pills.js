"use strict";

// The segmented pills the panel and the options bar use for a handful of exclusive choices.

import { html } from "../../html.js";

export function Pills({ label, value, options, onPick }) {
  const pills = html`<div class="pills">
    ${options.map(
      ([key, text]) => html`<button key=${key} type="button" class=${"pill" + (value === key ? " on" : "")}
                                    aria-pressed=${value === key} onClick=${() => onPick(key)}>${text}</button>`
    )}
  </div>`;
  return label
    ? html`<div class="knob-row pill-row"><span class="row-label">${label}</span>${pills}</div>`
    : pills;
}
