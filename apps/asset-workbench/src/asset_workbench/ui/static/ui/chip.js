"use strict";

// The filter chip (`.fchip`): the small round button of filters, saved searches and choice rows.
//
// `Chip` is one. With `on` it is a toggle (aria-pressed); without, an action. `role` "radio" or
// "tab" makes it one of a ChipGroup's choices instead (aria-checked / aria-selected). `count` is
// drawn after the label in mono; `onRemove` makes it a chip that stands for something set, with
// a clear button in it, instead of a button of its own. `expanded` is for a chip that opens
// something beneath it.
//
// `ChipGroup` is a row of them over `options` (`[value, label, count?]` or `{value, label, count,
// title, disabled, className}`): `value` an array chooses several (toggles), one value chooses
// one (`kind` "radio", or "tab" when each shows a different panel).

import { html } from "../lib/html.js";
import { IconX } from "./icons.js";
import { t } from "../lib/i18n.js";

export function Chip({ on, onClick, onRemove, removeLabel, role, count, title, disabled, expanded, className = "", label, children }) {
  const cls = "fchip" + (on ? " on" : "") + (className ? " " + className : "");
  const body = html`${children}${count != null && count !== false && html` <span class="mono">${count}</span>`}`;
  if (onRemove) {
    return html`<span class=${cls}>${body}
      <button type="button" aria-label=${removeLabel || t("clear {what}", { what: label || "" })} onClick=${onRemove}><${IconX} size="xs" /></button></span>`;
  }
  const state =
    role === "radio" ? { "aria-checked": !!on } : role === "tab" ? { "aria-selected": !!on } : on === undefined ? {} : { "aria-pressed": !!on };
  return html`<button type="button" class=${cls} role=${role} title=${title} aria-label=${label} disabled=${disabled}
    aria-expanded=${expanded} onClick=${onClick} ...${state}>${body}</button>`;
}

const optionOf = (o) => (Array.isArray(o) ? { value: o[0], label: o[1], count: o[2] } : o);

export function ChipGroup({ label, options, value, onChange, kind = "radio", className = "", chipClass = "", disabled }) {
  const many = Array.isArray(value);
  const role = many ? null : kind;
  const groupRole = many ? "group" : kind === "tab" ? "tablist" : "radiogroup";
  const toggle = (v) => onChange(many ? (value.includes(v) ? value.filter((x) => x !== v) : [...value, v]) : v);
  return html`<div class=${className} role=${groupRole} aria-label=${label}>
    ${options.map(optionOf).map((o) => html`<${Chip} key=${String(o.value)} role=${role}
      on=${many ? value.includes(o.value) : value === o.value} count=${o.count} title=${o.title}
      disabled=${disabled || o.disabled} className=${[chipClass, o.className].filter(Boolean).join(" ")}
      onClick=${() => toggle(o.value)}>${o.label}<//>`)}
  </div>`;
}

// A tag that is set, with its clear button (`.tag-chip.live`): the tag editor's tags and a saved
// prompt's. `onRemove` clears it.
export function TagChip({ tag, onRemove, removeLabel }) {
  return html`<span class="tag-chip live">${tag}
    <button type="button" aria-label=${removeLabel || t("remove tag {tag}", { tag })} onClick=${onRemove}><${IconX} size="xs" /></button></span>`;
}
