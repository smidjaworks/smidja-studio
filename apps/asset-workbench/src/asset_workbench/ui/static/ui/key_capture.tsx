// A key as a button (keys canvas 2026-10-27, K1): click it, press the keys it should be, and that
// is its chord. Escape cancels, Backspace or Delete clears it (`onChange(null)`), a modifier
// pressed alone is waited past; leaving the button cancels too. `fixed` draws it greyed with a
// lock: a key that cannot change. `value` is a chord ("ctrl+shift+z") or null for none.

import type { JSX } from "preact";
import { useRef, useState } from "../vendor/hooks.module.js";
import { useKeys } from "../lib/keys.js";
import { chordOf, chordText } from "../lib/keymap.js";
import { IconLock } from "./icons.js";
import { t } from "../lib/i18n.js";

type KeyCaptureProps = { value: string | null; label: string; fixed?: boolean; onChange: (chord: string | null) => void };

const JUST_CAPTURED_MS = 400; // a click this soon after a capture is the bound key's own

// Whether the button is waiting for keys, and the key layer that hears them while it is.
function useCapture(onChange: (chord: string | null) => void) {
  const [isCapturing, setCapturing] = useState(false);
  // A key pressed to bind it can also press the button (space, enter): the click right after a
  // capture is not a new one.
  const capturedAt = useRef(0);
  const done = (chord: string | null | undefined) => {
    capturedAt.current = Date.now();
    setCapturing(false);
    if (chord !== undefined) onChange(chord);
  };
  useKeys((event: KeyboardEvent) => {
    event.preventDefault();
    const key = (event.key || "").toLowerCase();
    if (key === "escape") { done(undefined); return true; }
    if ((key === "backspace" || key === "delete") && !event.ctrlKey && !event.altKey && !event.shiftKey) { done(null); return true; }
    const chord = chordOf(event);
    if (chord) done(chord);
    return true;
  }, { modal: true, typing: true, active: isCapturing });
  const isJustCaptured = () => Date.now() - capturedAt.current < JUST_CAPTURED_MS;
  return { isCapturing, setCapturing, isJustCaptured };
}

export function KeyCapture({ value, label, fixed = false, onChange }: KeyCaptureProps): JSX.Element {
  const { isCapturing, setCapturing, isJustCaptured } = useCapture(onChange);
  const handleClick = () => {
    if (fixed || isJustCaptured()) return;
    setCapturing((isOn) => !isOn);
  };
  return (
    <button type="button" class={"key-capture" + (isCapturing ? " capturing" : "") + (fixed ? " fixed" : "")}
      aria-label={label} aria-pressed={isCapturing} disabled={fixed}
      title={fixed ? t("this key cannot be changed") : t("click, then press the new key")}
      onClick={handleClick} onBlur={() => setCapturing(false)}>
      {isCapturing
        ? <span class="key-capture-wait">{t("press keys…")} <kbd>esc</kbd> {t("cancels")} · <kbd>⌫</kbd> {t("clears")}</span>
        : <kbd>{value ? chordText(value) : t("none")}</kbd>}
      {fixed && <IconLock size="xs" />}
    </button>
  );
}
