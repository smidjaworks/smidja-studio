// @ts-check
"use strict";

// A 3×3 picker of where something stays put as it is resized or placed: top-left to bottom-right.
// `options` maps a cell (0-8, row by row: 4 the centre, 7 the bottom-centre) to the value it stands
// for and the words it is named by; a cell not in it is drawn but cannot be chosen, so a caller
// offers only what it can do. `caption` goes beside it.

import { html } from "../lib/html.js";

/**
 * @param {{
 *   label: string,
 *   value: string,
 *   options: Record<number, { value: string, label: string }>,
 *   onChange: (value: string) => void,
 *   caption?: any,
 * }} props
 */
export function AnchorGrid({ label, value, options, onChange, caption = null }) {
  return html`<div class="anchor-grid-row">
    <div class="anchor-grid" role="group" aria-label=${label}>
      ${Array.from({ length: 9 }, (_, cell) => {
        const option = options[cell];
        const on = !!option && option.value === value;
        return html`<button type="button" key=${cell} class=${"anchor-cell" + (on ? " on" : "")} disabled=${!option}
          aria-pressed=${option ? on : undefined} aria-label=${option ? option.label : undefined} title=${option ? option.label : undefined}
          onClick=${() => option && onChange(option.value)}></button>`;
      })}
    </div>
    ${caption && html`<span class="anchor-grid-caption">${caption}</span>`}
  </div>`;
}
