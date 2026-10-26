"use strict";

// What a page or a panel shows when it has nothing to list, and while it is reading.
//
// `EmptyState` on a page is centred: the place's icon in a dashed square, a title, a line saying
// how things get here, and the one action that adds the first (`action`, a button). `inline` is
// the panel's form: no icon, left-aligned, title and line run together. `Loading` is the line
// shown while a list is read, centred on a page and left-aligned inline.

import { html } from "../lib/html.js";
import { t } from "../lib/i18n.js";

// icon     an icon component (IconLibrary, IconPlus, ...); a string is drawn as it is
// title    the headline ("nothing saved yet")
// children the line under it
// action   a button (or any node) under the line
export function EmptyState({ icon: Icon, title, action, inline = false, className = "", children }) {
  if (inline) {
    return html`<div class=${"empty-inline" + (className ? " " + className : "")}>
      ${title && html`<span class="empty-title">${title}</span>`}
      ${children && html`<span class="hint">${children}</span>`}
      ${action}
    </div>`;
  }
  return html`<div class=${"empty-state" + (className ? " " + className : "")}>
    ${Icon && html`<div class="empty-glyph" aria-hidden="true">${typeof Icon === "string" ? Icon : html`<${Icon} size=${20} />`}</div>`}
    ${title && html`<h2>${title}</h2>`}
    ${children && html`<p class="hint">${children}</p>`}
    ${action}
  </div>`;
}

export function Loading({ inline = false, children = t("loading…") }) {
  return html`<div class=${inline ? "loading-line" : "loading"} role="status">${children}</div>`;
}
