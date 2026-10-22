"use strict";

// Pieces more than one tool puts in the options bar.

import { html } from "../../../html.js";

export function Swatch({ settings, setSettings }) {
  return html`<label class="option">colour
    <input type="color" class="swatch" value=${settings.colour}
           onInput=${(e) => setSettings({ colour: e.currentTarget.value })} />
  </label>`;
}

export function Hint({ tool }) {
  return html`<span class="option-hint">${tool.hint}</span>`;
}
