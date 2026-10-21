"use strict";

// The modal shell every dialog shares: the scrim (a click on it closes), the
// `.dialog` box with its role and accessible name, and Escape. Callers still draw
// their own `.dialog-header`, `.dialog-body` and `.dialog-footer` inside it.
//
// Escape closes one layer, the innermost: dialogs register in the order they open, so
// a picker opened from a dialog closes first, and the enlarged-image viewer
// (`.lbx-scrim`, which handles Escape itself) is left to close before either.

import { useLayoutEffect, useRef } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconX } from "./icons.js";

const openDialogs = [];

// label        the accessible name (and what tests find the dialog by)
// wide         the roomier box
// className    extra classes on the box; scrimClass on the scrim
// locked       a dialog busy with a job: neither Escape nor a click on the scrim closes it
// role         "alertdialog" for a question that must be answered
export function Dialog({ label, onClose, wide = false, className = "", scrimClass = "", locked = false, role = "dialog", children }) {
  // The key handler is bound once, so it reads the props from here, not from the render it was made in.
  const latest = useRef({ onClose, locked });
  latest.current = { onClose, locked };

  // From the first paint, so an Escape pressed the moment a dialog opens closes it.
  useLayoutEffect(() => {
    const me = {};
    openDialogs.push(me);
    const onKey = (event) => {
      if (event.key !== "Escape" || openDialogs[openDialogs.length - 1] !== me) return;
      if (document.querySelector(".lbx-scrim") || latest.current.locked) return;
      if (role === "alertdialog") event.preventDefault();
      latest.current.onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      openDialogs.splice(openDialogs.indexOf(me), 1);
    };
  }, []);

  return html`<div class=${"dialog-scrim" + (scrimClass ? " " + scrimClass : "")}
    onClick=${(e) => e.target === e.currentTarget && !locked && onClose()}>
    <div class=${"dialog" + (wide ? " wide" : "") + (className ? " " + className : "")} role=${role} aria-label=${label}>
      ${children}
    </div>
  </div>`;
}

// The dialog's title row with its close button. `disabled` holds the button while a job runs.
export function DialogHeader({ title, onClose, disabled = false }) {
  return html`<div class="dialog-header">
    <span>${title}</span>
    <button type="button" class="icon-btn" title="close" aria-label="close" disabled=${disabled} onClick=${onClose}><${IconX} size=${15} /></button>
  </div>`;
}
