// The modal shell every dialog shares: the scrim (a click on it closes), the
// `.dialog` box with its role and accessible name, and Escape. Callers still draw
// their own `.dialog-header`, `.dialog-body` and `.dialog-footer` inside it.
//
// A dialog is a modal key layer (lib/keys.js): Escape closes the innermost one only, a picker
// opened from a dialog first, the enlarged-image viewer over either before both, and nothing
// under an open dialog hears a key.
//
// Focus moves into the box when it opens (unless a field inside already took it) and goes back
// to what had it, the button that opened it, when it closes.

import type { ComponentChildren, JSX } from "preact";
import { useEffect, useRef } from "../vendor/hooks.module.js";
import { useKeys } from "../lib/keys.js";
import { IconX } from "./icons.js";
import { t } from "../lib/i18n.js";

// label        the accessible name (and what tests find the dialog by)
// size         "small" 480 wide, as tall as it needs (a question, a short form); "medium" 880 and
//              "large" 1120 wide, each one height whatever its tab or step shows, the body scrolling
//              inside (canvas 2026-10-23, 5A). The height follows the window up to a ceiling: 86% of
//              it, at most 820 (medium) or 1000 (large)
// wide         a medium or large dialog whose body is a grid of pictures or clips: its width follows
//              the window too, 94% of it, at most 1600
// className    extra classes on the box; scrimClass on the scrim
// locked       a dialog busy with a job: neither Escape nor a click on the scrim closes it
// role         "alertdialog" for a question that must be answered
// onKey        `(event, key)` the dialog's own keys, asked before Escape; true when it took one
type DialogProps = {
  label: string;
  onClose: () => void;
  size?: "" | "small" | "medium" | "large";
  wide?: boolean;
  className?: string;
  scrimClass?: string;
  locked?: boolean;
  role?: "dialog" | "alertdialog";
  onKey?: ((event: KeyboardEvent, key: string) => boolean | void) | null;
  children?: ComponentChildren;
};

// Focus into the box as it opens, unless a field inside took it; back to what had it as it closes.
// Also for a page that takes the window as a dialog would (settings).
export function useFocusInside<Box extends HTMLElement = HTMLDivElement>(): { current: Box | null } {
  const boxRef = useRef<Box | null>(null);
  useEffect(() => {
    const before = document.activeElement as HTMLElement | null;
    const box = boxRef.current;
    if (box && !box.contains(document.activeElement)) box.focus({ preventScroll: true });
    return () => {
      if (before && before.isConnected && typeof before.focus === "function") before.focus({ preventScroll: true });
    };
  }, []);
  return boxRef;
}

export function Dialog({ label, onClose, size = "", wide = false, className = "", scrimClass = "", locked = false, role = "dialog", onKey = null, children }: DialogProps): JSX.Element {
  useKeys((event: KeyboardEvent, key: string) => {
    if (onKey && onKey(event, key)) return true;
    if (key !== "escape") return false;
    if (!locked) {
      if (role === "alertdialog") event.preventDefault();
      onClose();
    }
    return true;
  }, { modal: true, typing: "escape" });
  const boxRef = useFocusInside();
  return (
    <div class={"dialog-scrim" + (scrimClass ? " " + scrimClass : "")}
      onClick={(event) => event.target === event.currentTarget && !locked && onClose()}>
      <div ref={boxRef} tabindex={-1} class={"dialog " + (size || "small") + (wide ? " wide" : "") + (className ? " " + className : "")} role={role} aria-label={label}>
        {children}
      </div>
    </div>
  );
}

type DialogHeaderProps = {
  title: ComponentChildren;
  step?: ComponentChildren;
  onClose: () => void;
  disabled?: boolean;
  closeTitle?: string;
  children?: ComponentChildren;
};

// The dialog's title row with its close button. `disabled` holds the button while a job runs;
// `step` is a quieter line after the title ("1 of 2 · choose a picture"); `children` sit between
// the title and the close button (a view switch, a row of rounds; a `.grow` among them places them);
// `closeTitle` says more than "close" where closing does something.
export function DialogHeader({ title, step, onClose, disabled = false, closeTitle = t("close"), children }: DialogHeaderProps): JSX.Element {
  return (
    <div class="dialog-header">
      <span>{title}{step && <span class="dsc-step">{step}</span>}</span>
      {children}
      <button type="button" class="icon-btn" title={closeTitle} aria-label={t("close")} disabled={disabled} onClick={onClose}><IconX size="md" /></button>
    </div>
  );
}
