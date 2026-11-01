"use strict";

// Pieces more than one tool puts in the options bar.

import { html } from "../../../../lib/html.js";
import { Pills } from "../pills.js";
import { HOWS } from "../select.js";
import { ColorBox } from "../../../../ui/color_box.js";

// `palette` gives the frame's own colours as the picker opens; `sample` arms its pipette (ColorBox onSample).
export function Swatch({ settings, setSettings, palette, sample = null }) {
  return html`<span class="option">colour
    <${ColorBox} label="colour" value=${settings.colour} palette=${palette} onSample=${sample}
      onInput=${(e) => setSettings({ colour: e.currentTarget.value })} />
  </span>`;
}

export function Hint({ tool }) {
  return html`<span class="option-hint">${tool.hint}</span>`;
}

// A select tool's part: its own knobs (`children`), then new, add or take, then its hint.
export function HowOptions({ tool, settings, setSettings, children }) {
  return html`${children}
    <${Pills} value=${settings.selectHow} options=${HOWS} onPick=${(selectHow) => setSettings({ selectHow })} />
    <${Hint} tool=${tool} />`;
}
