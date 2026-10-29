// @ts-check
"use strict";

// The on/off and one-of-a-few controls: Switch (a setting), Check (a row in a list) and
// Segmented (two to four views of the same thing).

import { html } from "../lib/html.js";

// `ariaLabel` names a switch that has no caption of its own (one in a table row).
/**
 * @param {{
 *   label?: Children,
 *   title?: string,
 *   checked: boolean,
 *   onChange: (event: Event) => void,
 *   ariaLabel?: string,
 * }} props
 */
export function Switch({ label, title, checked, onChange, ariaLabel }) {
  return html`<label class="switch" title=${title}>
    <input type="checkbox" checked=${checked} aria-label=${ariaLabel} onChange=${onChange} />
    <span class="track"><span class="thumb"></span></span>
    <span class="switch-label">${label}</span>
  </label>`;
}

// A plain tick box, for choosing rows in a list (a Switch is for a setting that is on or off).
// It stays a visible native input, so it is found and ticked like one.
/**
 * @param {{
 *   label?: Children,
 *   title?: string,
 *   checked: boolean,
 *   onChange: (event: Event) => void,
 *   ariaLabel?: string,
 *   disabled?: boolean,
 * }} props
 */
export function Check({ label, title, checked, onChange, ariaLabel, disabled = false }) {
  return html`<label class="check-row" title=${title}>
    <input type="checkbox" checked=${checked} disabled=${disabled} aria-label=${ariaLabel} onChange=${onChange} />
    ${label && html`<span>${label}</span>`}
  </label>`;
}

// Two to four views of the same thing, one on at a time: the `.fseg` group. `options` are
// [value, label] pairs, or {value, label, disabled, title, className} when an option needs
// more; a label may be a node (a count beside the words). `onChange(value)` gets the
// option's own value, so numbers stay numbers. `label` is the group's accessible name.
/**
 * @param {{
 *   label: string,
 *   value: any,
 *   options: ReadonlyArray<Segment>,
 *   onChange: (value: any) => void,
 *   wide?: boolean,
 *   className?: string,
 *   disabled?: boolean,
 * }} props
 */
export function Segmented({ label, value, options, onChange, wide = false, className = "", disabled = false }) {
  return html`<div class=${"fseg" + (wide ? " wide" : "") + (className ? " " + className : "")} role="group" aria-label=${label}>
    ${options.map((o) => {
      const option = Array.isArray(o) ? { value: o[0], label: o[1] } : o;
      const on = option.value === value;
      return html`<button type="button" key=${String(option.value)} class=${(on ? "on " : "") + (option.className || "")}
        aria-pressed=${on} disabled=${disabled || option.disabled} title=${option.title}
        aria-label=${typeof option.label === "string" ? undefined : option.title}
        onClick=${() => onChange(option.value)}>${option.label}</button>`;
    })}
  </div>`;
}
