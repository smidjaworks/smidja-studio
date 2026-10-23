"use strict";

// "Are you sure": one question before something that cannot be undone. Enter
// answers yes (the yes button has the focus), Esc or the scrim answers no.

import { useLayoutEffect, useRef } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { useAction } from "../ui/action.js";

// `onConfirm` may return a promise; the dialog closes once it settles to anything but false.
export function ConfirmDialog({ title, body, action, onConfirm, onClose }) {
  const { busy, run } = useAction();
  const yes = useRef(null);
  const go = () => run(onConfirm, { onDone: (ok) => ok !== false && onClose() });

  // The listener reads the newest handlers, so a caller passing fresh arrows each render is fine.
  const latest = useRef(null);
  latest.current = { go, onClose };

  useLayoutEffect(() => { if (yes.current) yes.current.focus(); }, []);
  // Enter answers: the focused button, or yes. The dialog is modal, so nothing under the
  // question (a grid, the viewer) hears a key while it is open.
  const onKey = (event, key) => {
    if (key !== "enter") return false;
    event.preventDefault();
    const focused = document.activeElement;
    if (focused && focused.closest(".confirm-dialog") && focused.tagName === "BUTTON") focused.click();
    else latest.current.go();
    return true;
  };

  return html`<${Dialog} role="alertdialog" className="confirm-dialog" scrimClass="confirm" label=${title} locked=${busy} onClose=${onClose} onKey=${onKey}>
      <${DialogHeader} title=${title} onClose=${onClose} />
      ${body && html`<div class="dialog-body"><span class="hint">${body}</span></div>`}
      <div class="dialog-footer">
        <button class="btn tonal" onClick=${onClose}>cancel</button>
        <button class="btn filled danger" ref=${yes} disabled=${busy} onClick=${go}>${action}</button>
      </div>
  </${Dialog}>`;
}
