"use strict";

// The star of one picture: on a thumbnail, in a row of actions, or as a read-only mark.

import { html } from "../lib/html.js";
import { ICON, IconStar } from "../ui/icons.js";

// Over a thumbnail it is the round button that shows on hover; `inline` puts it in a row of
// actions, always shown, and lets the click reach the row; `readOnly` only marks a starred one (an
// empty space of the same width when not starred, so a list stays lined up). `label` names what
// is starred.
export function StarButton({ on, onClick, size = "md", inline = false, readOnly = false, label = "this image" }) {
  if (readOnly) {
    return on
      ? html`<span class="star-mark" role="img" aria-label="starred" title="starred"><${IconStar} size=${size} filled=${true} /></span>`
      : html`<span class="star-mark" style=${{ width: (ICON[size] || size) + "px" }}></span>`;
  }
  return html`<button type="button" class=${"star-btn" + (inline ? " inline" : "") + (on ? " on" : "")} aria-pressed=${on}
    aria-label=${(on ? "unstar " : "star ") + label}
    title=${on ? "starred" : "star"}
    onClick=${(e) => { if (!inline) e.stopPropagation(); onClick(); }}>
    <${IconStar} size=${size} filled=${on} />
  </button>`;
}
