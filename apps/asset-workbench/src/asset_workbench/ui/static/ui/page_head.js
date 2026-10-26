"use strict";

// The head of a place or a catalog page, on two lines: the title with its count and a line
// saying what the page is, then a row of the page's search, filters and tools (`children`;
// a `<span class="grow">` pushes what follows to the right). Without children it is one line;
// `aside` then sits at that line's right end (the board's "saved").

import { html } from "../lib/html.js";

// count  a short tally after the title ("24 images · 3 projects")
// hint   what the page holds, in a word or two
// aside  a word at the right of the title line
export function PageHead({ title, count, hint, aside = null, className = "", children }) {
  return html`<div class=${"page-head" + (className ? " " + className : "")}>
    <div class="page-head-top">
      <h2 class="stage-title">${title}</h2>
      ${count && html`<span class="count">${count}</span>`}
      ${hint && html`<span class="hint">${hint}</span>`}
      ${aside && html`<span class="page-head-aside">${aside}</span>`}
    </div>
    ${children && html`<div class="page-head-tools">${children}</div>`}
  </div>`;
}
