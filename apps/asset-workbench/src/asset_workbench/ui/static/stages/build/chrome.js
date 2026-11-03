"use strict";

// The heading row every stage opens with. The rest of the page around the
// stages -- title bar, tabs, stepper -- is the host's.

import { html } from "../../lib/html.js";
import { folderName } from "../../lib/format.js";

// What it does, a word of status, the folder it reads (its last name, the
// whole path on hover), anything else the stage puts beside those, and its
// actions pushed to the right.
/** @param {{ title: Children, count?: Children, folder?: string, actions?: Children, children?: Children }} props */
export function StageHead({ title, count, folder, actions, children }) {
  return html`<div class="stage-head">
    <span class="stage-title">${title}</span>
    ${count != null && html`<span class="count">${count}</span>`}
    ${folder && html`<span class="subtitle" title=${folder}>${folderName(folder)}</span>`}
    ${children}
    ${actions && html`<span class="grow"></span><div class="actions">${actions}</div>`}
  </div>`;
}
