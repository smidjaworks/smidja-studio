"use strict";

// The pieces the stages are built from, as preact components: the inline
// "knob" row (Switch, Select, NumberField, TextField) that the prompts and
// generate forms use, matching sprite-workbench's shared vocabulary. Kept
// deliberately small -- add a widget here when a second stage needs it, not
// before.

import { html } from "./html.js";

export function Switch({ label, title, checked, onChange }) {
  return html`<label class="switch" title=${title}>
    <input type="checkbox" checked=${checked} onChange=${onChange} />
    <span class="track"><span class="thumb"></span></span>
    <span class="switch-label">${label}</span>
  </label>`;
}

export function Select({ label, title, value, options, onChange }) {
  return html`<label class="knob" title=${title}>${label}
    <select class="select" value=${value} onChange=${onChange}>
      ${options.map(
        (option) => html`<option value=${option}>${option}</option>`
      )}
    </select>
  </label>`;
}

export function NumberField({
  label,
  title,
  value,
  min,
  max,
  step,
  placeholder,
  onInput,
}) {
  return html`<label class="knob" title=${title}>${label}
    <input type="number" class="select number" value=${value} min=${min}
           max=${max} step=${step} placeholder=${placeholder} onInput=${onInput} />
  </label>`;
}

export function TextField({ label, title, value, placeholder, onInput }) {
  return html`<label class="knob" title=${title}>${label}
    <input type="text" class="select text" value=${value}
           placeholder=${placeholder} onInput=${onInput} />
  </label>`;
}
