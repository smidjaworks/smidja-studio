"use strict";

// One slider for every range on the build pages, with its value read back beside it.

import { html } from "../../lib/html.js";

// A slider with its value, in one of the three rows it sits in: `knob` (pick's knob row),
// `option` (the edit options bar, the value in a chip) and `row` (a panel row: label, track,
// value). `onInput` gets the input event, as a native range's does.
export function Slider({ label, title, min, max, step, value, unit = "", onInput, layout = "knob" }) {
  const track = html`<input type="range" min=${min} max=${max} step=${step} value=${value} aria-label=${label} onInput=${onInput} />`;
  if (layout === "row") {
    return html`<label class="knob-row" title=${title}>
      <span class="row-label">${label}</span>${track}<b class="row-value">${value}${unit}</b>
    </label>`;
  }
  if (layout === "option") {
    return html`<label class="option" title=${title}>${label}${track}<${ValueChip}>${value}${unit}<//></label>`;
  }
  return html`<label class="knob" title=${title}>${label}${track}<span class="value">${value}${unit}</span></label>`;
}

// A value read back in a chip, as the edit options bar shows a slider's.
export function ValueChip({ children }) {
  return html`<span class="value-chip">${children}</span>`;
}
