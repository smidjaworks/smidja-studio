"use strict";

// The head of a place or a catalog page, on two lines: the title with its count and a line
// saying what the page is, then a row of the page's search, filters and tools (`children`;
// a `<span class="grow">` pushes what follows to the right). Without children it is one line.

import { html } from "../lib/html.js";

// after  what follows the title on its line, before the count: the board's switcher
// count  a short tally after the title ("24 images · 3 projects")
// hint   what the page holds, in a word or two
export function PageHead({ title, after = null, count, hint, className = "", children }) {
  return html`<div class=${"page-head" + (className ? " " + className : "")}>
    <div class="page-head-top">
      <h2 class="stage-title">${title}</h2>
      ${after}
      ${count && html`<span class="count">${count}</span>`}
      ${hint && html`<span class="hint">${hint}</span>`}
    </div>
    ${children && html`<div class="page-head-tools">${children}</div>`}
  </div>`;
}
