// @ts-check
"use strict";

// One setting on a settings page: its name and a line on what it is for on the left, the control
// on the right ("saved ✓" by the name for a moment after it was kept, a refusal under the row).
// `wide` puts the control under the words, across the row (a folder field with its list).
// `crumb` names the section above the name, where a search gathered rows from every section.
// Rows stand in a `SettingGroup`, a panel with a line between them.

import { html } from "../lib/html.js";
import { t } from "../lib/i18n.js";
import { IconCheck } from "./icons.js";

/**
 * `warn` is a line under the row that is not a refusal (a key that also runs something else).
 * @param {{
 *   label: Children,
 *   hint?: Children,
 *   crumb?: Children,
 *   saved?: boolean,
 *   error?: Children,
 *   warn?: Children,
 *   wide?: boolean,
 *   children?: Children,
 * }} props
 */
export function SettingRow({ label, hint = null, crumb = null, saved = false, error = null, warn = null, wide = false, children }) {
  return html`<div class=${"set-row" + (wide ? " wide" : "")}>
    <div class="set-row-words">
      ${crumb && html`<span class="set-row-crumb">${crumb} ›</span>`}
      <span class="set-row-name">${label}${saved && html`<span class="field-saved"><${IconCheck} size="xs" /> ${t("saved")}</span>`}</span>
      ${hint && html`<span class="set-row-hint">${hint}</span>`}
    </div>
    <div class="set-row-control">${children}</div>
    ${error && html`<p class="set-row-error" role="alert">${error}</p>`}
    ${!error && warn && html`<p class="set-row-warn">${warn}</p>`}
  </div>`;
}

/** `title` is drawn as the group's head (a place's name over its keys); `label` names it either way.
 * @param {{ label?: string, title?: Children, children?: Children }} props */
export function SettingGroup({ label, title = null, children }) {
  return html`<div class="set-group" role="group" aria-label=${label}>
    ${title && html`<div class="set-group-title">${title}</div>`}
    ${children}
  </div>`;
}
