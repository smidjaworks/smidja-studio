"use strict";

// The modal shell every dialog shares: the scrim (a click on it closes), the
// `.dialog` box with its role and accessible name, and Escape. Callers still draw
// their own `.dialog-header`, `.dialog-body` and `.dialog-footer` inside it.
//
// A dialog is a modal key layer (lib/keys.js): Escape closes the innermost one only, a picker
// opened from a dialog first, the enlarged-image viewer over either before both, and nothing
// under an open dialog hears a key.

import { html } from "../lib/html.js";
import { useKeys } from "../lib/keys.js";
import { IconX } from "./icons.js";

// label        the accessible name (and what tests find the dialog by)
// wide         the roomier box
// className    extra classes on the box; scrimClass on the scrim
// locked       a dialog busy with a job: neither Escape nor a click on the scrim closes it
// role         "alertdialog" for a question that must be answered
// onKey        `(event, key)` the dialog's own keys, asked before Escape; true when it took one
export function Dialog({ label, onClose, wide = false, className = "", scrimClass = "", locked = false, role = "dialog", onKey = null, children }) {
  useKeys((event, key) => {
    if (onKey && onKey(event, key)) return true;
    if (key !== "escape") return false;
    if (!locked) {
      if (role === "alertdialog") event.preventDefault();
      onClose();
    }
    return true;
  }, { modal: true, typing: "escape" });

  return html`<div class=${"dialog-scrim" + (scrimClass ? " " + scrimClass : "")}
    onClick=${(e) => e.target === e.currentTarget && !locked && onClose()}>
    <div class=${"dialog" + (wide ? " wide" : "") + (className ? " " + className : "")} role=${role} aria-label=${label}>
      ${children}
    </div>
  </div>`;
}

// The dialog's title row with its close button. `disabled` holds the button while a job runs;
// `step` is a quieter line after the title ("1 of 2 · choose a picture"); `children` sit between
// the title and the close button (a view switch, a row of rounds; a `.grow` among them places them);
// `closeTitle` says more than "close" where closing does something.
export function DialogHeader({ title, step, onClose, disabled = false, closeTitle = "close", children }) {
  return html`<div class="dialog-header">
    <span>${title}${step && html`<span class="dsc-step">${step}</span>`}</span>
    ${children}
    <button type="button" class="icon-btn" title=${closeTitle} aria-label="close" disabled=${disabled} onClick=${onClose}><${IconX} size=${15} /></button>
  </div>`;
}
