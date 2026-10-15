"use strict";

// "Are you sure": one question before something that cannot be undone. Enter
// answers yes (the yes button has the focus), Esc or the scrim answers no.

import { useLayoutEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconX } from "../ui/icons.js";

// `onConfirm` may return a promise; the dialog closes once it settles to anything but false.
export function ConfirmDialog({ title, body, action, onConfirm, onClose }) {
  const [busy, setBusy] = useState(false);
  const yes = useRef(null);
  const go = () => {
    if (busy) return;
    setBusy(true);
    Promise.resolve(onConfirm()).then((ok) => ok !== false && onClose()).finally(() => setBusy(false));
  };

  // The listener reads the newest handlers, so a caller passing fresh arrows each render is fine.
  const latest = useRef(null);
  latest.current = { go, onClose };

  useLayoutEffect(() => { if (yes.current) yes.current.focus(); }, []);
  // Laid down with the dialog, not a frame later, so a key pressed the moment it opens is its own.
  useLayoutEffect(() => {
    // Caught on the way down, so the page's own keys (a grid's, the viewer's) never see
    // them while the question is open: Esc must not close the viewer under it too.
    const onKey = (event) => {
      if (event.key === "Tab") return;
      event.stopPropagation();
      if (event.key === "Escape") { event.preventDefault(); latest.current.onClose(); }
      else if (event.key === "Enter") {
        event.preventDefault();
        const focused = document.activeElement;
        if (focused && focused.closest(".confirm-dialog") && focused.tagName === "BUTTON") focused.click();
        else latest.current.go();
      }
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, []);

  return html`<div class="dialog-scrim confirm" onClick=${(e) => e.target === e.currentTarget && onClose()}>
    <div class="dialog confirm-dialog" role="alertdialog" aria-label=${title}>
      <div class="dialog-header">
        <span>${title}</span>
        <button class="icon-btn" title="close" aria-label="close" onClick=${onClose}><${IconX} size=${15} /></button>
      </div>
      ${body && html`<div class="dialog-body"><span class="hint">${body}</span></div>`}
      <div class="dialog-footer">
        <button class="btn tonal" onClick=${onClose}>cancel</button>
        <button class="btn filled danger" ref=${yes} disabled=${busy} onClick=${go}>${action}</button>
      </div>
    </div>
  </div>`;
}
