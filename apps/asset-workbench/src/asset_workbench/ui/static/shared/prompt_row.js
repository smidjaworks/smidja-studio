"use strict";

// One saved prompt as a card, wherever saved prompts are listed (the prompts place, its
// project list, the prompt library drawer): a thumbnail of the newest image kept with it,
// then its text, its tags, a line of what is known of it, and a line of its actions.
//
// `body` takes the text's place (an editor while it is edited). With `onPick` the card is a
// button, one option of a listbox (`selected`) unless `role` is null, its text cut to two lines
// and its actions left out. `children` (its variations, a dialog) follow under the card.

import { html } from "../lib/html.js";
import { Thumb, libraryRef } from "./thumb.js";

// render  the library entry of the image shown (the search's `render`); none draws an empty square
// title   a name over the text (its label), when it has one
// meta    the line under it: when and where it was saved, its versions
export function PromptRow({ render, title, text, body, tags, meta, actions, onPick, selected = false, role = "option", className = "", children }) {
  const cls = "srow " + className;
  const thumb = html`<${Thumb} className="srow-thumb" item=${render ? libraryRef(render) : null} w=${112} fallback="" />`;
  if (onPick) {
    return html`<button type="button" role=${role || undefined} class=${cls + (selected ? " on" : "")}
      aria-selected=${role === "option" ? selected : undefined} onClick=${onPick}>
      ${thumb}
      <span class="srow-main">
        ${title && html`<b class="srow-title">${title}</b>`}
        <span class="srow-text clamp">${text}</span>
        ${meta && html`<span class="hint mono">${meta}</span>`}
      </span>
    </button>`;
  }
  return html`<div class=${cls}>
    <div class="srow-card">
      ${thumb}
      <div class="srow-main">
        ${title && html`<b class="srow-title">${title}</b>`}
        ${body || html`<div class="plib-text">${text}</div>`}
        ${tags}
        ${meta && html`<div class="plib-meta">${meta}</div>`}
        ${actions && html`<div class="plib-meta srow-actions">${actions}</div>`}
      </div>
    </div>
    ${children}
  </div>`;
}
