"use strict";

// A list of facts about one thing (an image's parameters, an animation, a frame set, an
// activity event, a log entry): each a small grey term above its value, laid out in columns.
//
// `items` are `[label, value, options]` (falsy items are left out); options: `mono` sets the
// value in mono, `wide` gives it the whole row, `dim` greys it, `title` is a tooltip. A value
// of null or undefined reads `none` (default "—") in grey. `columns` is a number, or "auto" to
// fit as many as the width allows.

import { html } from "../lib/html.js";

export function Facts({ items, columns = 2, none = "—", className = "", label }) {
  const grid = columns === "auto" ? "repeat(auto-fill, minmax(150px, 1fr))" : `repeat(${columns}, minmax(0, 1fr))`;
  return html`<dl class=${"facts" + (className ? " " + className : "")} style=${`grid-template-columns: ${grid}`} aria-label=${label}>
    ${items.filter(Boolean).map(([term, value, o = {}]) => {
      const missing = value == null;
      return html`<div key=${term} class=${"fact" + (o.wide ? " wide" : "")}>
        <dt>${term}</dt>
        <dd class=${[o.mono && "mono", (o.dim || missing) && "dim"].filter(Boolean).join(" ") || undefined}
          title=${o.title}>${missing ? none : value}</dd>
      </div>`;
    })}
  </dl>`;
}
