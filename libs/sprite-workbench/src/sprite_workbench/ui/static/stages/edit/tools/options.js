"use strict";

// Pieces more than one tool puts in the options bar.

import { html } from "../../../html.js";
import { ColorBox } from "../../../components.js";

// `palette` gives the frame's own colours as the picker opens.
export function Swatch({ settings, setSettings, palette }) {
  return html`<span class="option">colour
    <${ColorBox} label="colour" value=${settings.colour} palette=${palette}
      onInput=${(e) => setSettings({ colour: e.currentTarget.value })} />
  </span>`;
}

export function Hint({ tool }) {
  return html`<span class="option-hint">${tool.hint}</span>`;
}
