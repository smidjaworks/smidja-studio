// @ts-check
"use strict";

// A key as a button (keys canvas 2026-10-27, K1): click it, press the keys it should be, and that
// is its chord. Escape cancels, Backspace or Delete clears it (`onChange(null)`), a modifier
// pressed alone is waited past; leaving the button cancels too. `fixed` draws it greyed with a
// lock: a key that cannot change. `value` is a chord ("ctrl+shift+z") or null for none.

import { useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useKeys } from "../lib/keys.js";
import { chordOf, chordText } from "../lib/keymap.js";
import { IconLock } from "./icons.js";
import { t } from "../lib/i18n.js";

/**
 * @param {{ value: string | null, label: string, fixed?: boolean, onChange: (chord: string | null) => void }} props
 */
export function KeyCapture({ value, label, fixed = false, onChange }) {
  const [capturing, setCapturing] = useState(false);
  // A key pressed to bind it can also press the button (space, enter): the click right after a
  // capture is not a new one.
  const captured = useRef(0);
  const done = (chord) => {
    captured.current = Date.now();
    setCapturing(false);
    if (chord !== undefined) onChange(chord);
  };
  useKeys((event) => {
    event.preventDefault();
    const k = (event.key || "").toLowerCase();
    if (k === "escape") { done(undefined); return true; }
    if ((k === "backspace" || k === "delete") && !event.ctrlKey && !event.altKey && !event.shiftKey) { done(null); return true; }
    const chord = chordOf(event);
    if (chord) done(chord);
    return true;
  }, { modal: true, typing: true, active: capturing });
  const click = () => {
    if (fixed || Date.now() - captured.current < 400) return;
    setCapturing((on) => !on);
  };
  return html`<button type="button" class=${"key-capture" + (capturing ? " capturing" : "") + (fixed ? " fixed" : "")}
    aria-label=${label} aria-pressed=${capturing} disabled=${fixed}
    title=${fixed ? t("this key cannot be changed") : t("click, then press the new key")}
    onClick=${click} onBlur=${() => setCapturing(false)}>
    ${capturing
      ? html`<span class="key-capture-wait">${t("press keys…")} <kbd>esc</kbd> ${t("cancels")} · <kbd>⌫</kbd> ${t("clears")}</span>`
      : html`<kbd>${value ? chordText(value) : t("none")}</kbd>`}
    ${fixed && html`<${IconLock} size="xs" />`}
  </button>`;
}
