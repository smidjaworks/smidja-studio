"use strict";

// What a page, a section or a slot shows when it has nothing, and while it is reading (UI
// consistency canvas 2026-10-26, board 3). Six kinds, one look each:
//
//   a page with nothing       EmptyState: the place's icon in a dashed square, a title, the line
//                             saying how things get here, the one action; centred
//   a section with nothing    EmptyState inline: the section's icon at the left of the title and
//                             the line, where the list would start
//   a slot with nothing       EmptySlot: a dashed box at the size its picture will have, the icon
//                             of what goes in, a word
//   needs something first     EmptyState needs: a warn-tinted note (inline) or a warn glyph (a
//                             page), whose action goes to the missing thing; never a red error
//   nothing matches           NoMatch: what hid it, and the way back
//   loading                   Loading: a small ring and what it reads, on a page, inline or in a
//                             slot, shown only after a moment so a quick read never flashes

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { t } from "../lib/i18n.js";
import { IconImage, IconRing, IconSearch, IconWarn } from "./icons.js";

const join = (...names) => names.filter(Boolean).join(" ");

// icon     an icon component (IconLibrary, IconPlus, ...); a string is drawn as it is
// title    the headline ("nothing saved yet"), what is missing, in lower case
// children the line under it: how it gets here
// action   a button (or any node) under the line; it goes to what is missing when `needs`
// needs    it cannot start until something else exists; the icon defaults to a warning
/**
 * @param {{ icon?: any, title?: Children, action?: Children, inline?: boolean, needs?: boolean, className?: string, children?: Children }} props
 */
export function EmptyState({ icon, title, action, inline = false, needs = false, className = "", children }) {
  const Icon = icon || (needs ? IconWarn : null);
  const glyph = (size) => Icon && (typeof Icon === "string" ? Icon : html`<${Icon} size=${size} />`);
  if (inline) {
    return html`<div class=${join("empty-inline", needs && "needs", className)} role=${needs ? "note" : undefined}>
      ${Icon && html`<span class="empty-icon" aria-hidden="true">${glyph("md")}</span>`}
      <div class="empty-text">
        ${title && html`<span class="empty-title">${title}</span>`}
        ${children && html`<span class="hint">${children}</span>`}
        ${action}
      </div>
    </div>`;
  }
  return html`<div class=${join("empty-state", needs && "needs", className)} role=${needs ? "note" : undefined}>
    ${Icon && html`<div class="empty-glyph" aria-hidden="true">${glyph(20)}</div>`}
    ${title && html`<h2>${title}</h2>`}
    ${children && html`<p class="hint">${children}</p>`}
    ${action}
  </div>`;
}

// The action of a `needs`: goes to the place that makes what is missing (`href` an address,
// "#/game?tab=pipelines").
export function GoTo({ href, children }) {
  return html`<a class="btn tonal empty-go" href=${href}>${children} →</a>`;
}

// A box that will hold a picture, a sheet or an animation. `className` gives it the size the
// picture will have, so nothing moves when it arrives; `small` sets the icon beside the word, for
// a box too low to stack them. `action` fills it (assign…), after the word.
export function EmptySlot({ icon: Icon = IconImage, small = false, action = null, className = "", style = undefined, children }) {
  return html`<div class=${join("empty-slot", small && "small", className)} style=${style}>
    ${Icon && html`<${Icon} size=${small ? "sm" : "lg"} />`}
    ${children && html`<span class="empty-slot-word">${children}</span>`}
    ${action}
  </div>`;
}

// There is something, but a search or filters hide all of it. `title` says what hid it ("nothing
// matches “fox”"), the line how much is hidden, `onClear` the way back (`clear` names it).
export function NoMatch({ title, icon = IconSearch, inline = false, onClear = null, clear = t("clear the search"), className = "", children }) {
  const action = onClear && html`<button type="button" class="btn tonal" onClick=${onClear}>${clear}</button>`;
  return html`<${EmptyState} className=${join("no-match", className)} icon=${icon} inline=${inline}
    title=${title} action=${action}>${children}<//>`;
}

// Says what it reads ("reading the sheet…"). `inline` sits where a section's list starts; `slot`
// is a box at its picture's size (`className` sizes it). Drawn after a moment, so a quick read
// never flashes; the ring stands still for reduced motion.
export const LOADING_DELAY = 250;

export function Loading({ inline = false, slot = false, className = "", children = t("loading…") }) {
  const [shown, setShown] = useState(false);
  useEffect(() => {
    const id = setTimeout(() => setShown(true), LOADING_DELAY);
    return () => clearTimeout(id);
  }, []);
  const kind = slot ? "empty-slot loading-slot" : inline ? "loading-line" : "loading";
  return html`<div class=${join(kind, className)} role="status">
    ${shown && html`<${IconRing} className="load-ring" spin=${true} size="sm" /><span>${children}</span>`}
  </div>`;
}
