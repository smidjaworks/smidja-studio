"use strict";

// A side drawer: a panel over the right edge of its page (the catalog's item and cell
// editors), with a head (an optional `lead` such as an avatar, the title, a hint and close),
// a scrolling body and a foot of actions. Unlike a Dialog it leaves the page usable beside
// it; Escape closes it, also from a field inside it.

import { html } from "../lib/html.js";
import { useKeys } from "../lib/keys.js";
import { IconX } from "./icons.js";

// label   the accessible name (defaults to the title, when that is text)
export function Drawer({ title, hint, lead = null, label, onClose, foot, children }) {
  useKeys((event, key) => key === "escape" && (onClose(), true), { typing: "escape" });
  return html`<aside class="cat-drawer" role="dialog" aria-label=${label || title}>
    <div class="cat-drawer-head">
      ${lead}
      <div class="grow"><h2>${title}</h2>${hint && html`<div class="hint">${hint}</div>`}</div>
      <button type="button" class="icon-btn" title="close" aria-label="close" onClick=${onClose}><${IconX} size=${15} /></button>
    </div>
    <div class="cat-drawer-body">${children}</div>
    ${foot && html`<div class="cat-drawer-foot">${foot}</div>`}
  </aside>`;
}
