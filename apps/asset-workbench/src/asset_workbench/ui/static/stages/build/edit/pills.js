"use strict";

// A handful of exclusive choices: a Segmented (the shared control), captioned on its own row
// when it has a label, as the panel's rows are.

import { html } from "../../../lib/html.js";
import { Segmented } from "../../../ui/toggles.js";

export function Pills({ label, value, options, onPick }) {
  const pills = html`<${Segmented} className="pills" label=${label || ""} value=${value} options=${options} onChange=${onPick} />`;
  return label
    ? html`<div class="knob-row pill-row"><span class="row-label">${label}</span>${pills}</div>`
    : pills;
}
