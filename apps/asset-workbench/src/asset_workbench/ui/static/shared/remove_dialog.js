"use strict";

// The one way anything is removed (canvas 2026-10-24, 1A): "remove <name>?", what goes with it as
// a table when anything else goes, what stays, "It cannot be undone.", and a filled red
// "remove <kind>" that has the focus, so Enter removes and Esc keeps. Every kind asks it the
// same way, from its ⋯ menu's "remove…", a drawer's red "remove…", Del on a focused card or a
// selection bar.
//
//   what      the name ("deer-walk", "the stored key") or, for many, "3 frame sets"
//   kind      the noun on the button: "remove set", "remove level"; `action` replaces the whole label
//   goes      `[label, count]` rows that go along; null while they are still counted (the button
//             waits), left out when only the thing itself goes
//   lead      the line over the table ("Goes with it (4 KB):")
//   stays     what is not touched, in a sentence or two
//   undone    the last line; a thing that can be brought back says how (a board)
//   onConfirm may return a promise; the dialog closes once it settles to anything but false

import { useLayoutEffect, useRef } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { useAction } from "../ui/action.js";
import { t } from "../lib/i18n.js";

export function RemoveDialog({ what, kind, action, title, goes, lead = t("Goes with it:"), stays, undone = t("It cannot be undone."), onConfirm, onClose }) {
  const { busy, run } = useAction();
  const yes = useRef(null);
  const counting = goes === null;
  const go = () => { if (!counting) run(onConfirm, { onDone: (ok) => ok !== false && onClose() }); };

  // The listener reads the newest handlers, so a caller passing fresh arrows each render is fine.
  const latest = useRef(null);
  latest.current = { go };

  useLayoutEffect(() => { if (yes.current) yes.current.focus(); }, [counting]);
  // Enter answers: the focused button, or remove. The dialog is modal, so nothing under the
  // question (a grid, the viewer) hears a key while it is open.
  const onKey = (event, key) => {
    if (key !== "enter") return false;
    event.preventDefault();
    const focused = document.activeElement;
    if (focused && focused.closest(".remove-dialog") && focused.tagName === "BUTTON") focused.click();
    else latest.current.go();
    return true;
  };

  const heading = title || t("remove {what}?", { what });
  return html`<${Dialog} role="alertdialog" className="confirm-dialog remove-dialog" scrimClass="confirm" label=${heading}
      locked=${busy} onClose=${onClose} onKey=${onKey}>
    <${DialogHeader} title=${heading} onClose=${onClose} />
    <div class="dialog-body remove-body">
      ${goes !== undefined && html`<p>${lead}</p>
        <table class="remove-counts" aria-label=${t("what goes with it")}>
          <tbody>
            ${counting
              ? html`<tr><td class="hint">${t("counting…")}</td><td></td></tr>`
              : goes.map(([label, n]) => html`<tr key=${label}><td>${label}</td><td class="num">${n}</td></tr>`)}
          </tbody>
        </table>`}
      ${stays && html`<p class="hint">${stays}</p>`}
      <p class="hint">${undone}</p>
    </div>
    <div class="dialog-footer">
      <span class="hint grow remove-keys"><kbd>enter</kbd> ${t("remove")} · <kbd>esc</kbd> ${t("keep")}</span>
      <button type="button" class="btn text" onClick=${onClose}>${t("cancel")}</button>
      <button type="button" class="btn filled danger" ref=${yes} disabled=${busy || counting} onClick=${go}>
        ${busy ? t("removing…") : action || t("remove {kind}", { kind })}</button>
    </div>
  </${Dialog}>`;
}
