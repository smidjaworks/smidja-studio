"use strict";

// The layers strip as the build stages use it (edit's canvas 2026-10-25, B2; compose's 5B): the
// shared strip (shared/layers_strip.js) with the selected row's opacity at the top of its foot.
// `opacity` ({ value, title, onInput }) is that slider; every other prop is the shared strip's.

import { html } from "../../lib/html.js";
import { t } from "../../lib/i18n.js";
import { LayersStrip as Strip } from "../../shared/layers_strip.js";
import { Slider } from "./components.js";

export function LayersStrip({ opacity = null, ...props }) {
  return html`<${Strip} ...${props}
    footTop=${opacity && html`<${Slider} layout="row" label=${t("opacity")} min="0" max="100" unit="%" value=${opacity.value}
      title=${opacity.title} onInput=${opacity.onInput} />`} />`;
}
