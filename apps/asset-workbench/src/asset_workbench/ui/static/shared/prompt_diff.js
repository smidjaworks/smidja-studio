"use strict";

// What changed from one prompt to another, word by word: added words underlined, removed ones
// struck. The prompt library's versions and the writer's chat both draw it.

import { html } from "../lib/html.js";
import { diffWords } from "../lib/diff.js";

export function PromptDiff({ before, after, className = "plib-text", label = "what changed from this version to now" }) {
  return html`<div class=${className} aria-label=${label}>
    ${diffWords(before, after).map((part, i) => part.kind === "same"
      ? html`<span key=${i}>${part.text} </span>`
      : part.kind === "add" ? html`<ins key=${i}>${part.text} </ins>` : html`<del key=${i}>${part.text} </del>`)}
  </div>`;
}
