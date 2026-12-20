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
//
// Enter presses the foot's filled button (its yes), once, for every dialog: not while the focus is
// on a button, a link, a select or in a textarea (they take Enter themselves), nor when a field
// already took it (a suggestion picked: it preventDefaults), nor while that
// button is disabled. A dialog's own `onKey` is asked first.

import type { ComponentChildren, JSX } from "preact";
import { createContext } from "../vendor/preact.module.js";
import { useContext, useEffect, useRef } from "../vendor/hooks.module.js";
import { isTyping, useKeys } from "../lib/keys.js";
import { IconX } from "./icons.js";
import { t } from "../lib/i18n.js";

// label        the accessible name (and what tests find the dialog by)
// size         as big as its fields (desktop look canvas 2026-12-04, G): "small" 480 wide (a question,
//              a name), "form" 560 (a form of a few fields: an export, an import, a connection),
//              "medium" 880 (a table or a list beside its fields), each as tall as it needs up to
//              86% of the window, at most 820, the body scrolling past that; a medium dialog with
//              tabs keeps that height on every tab, so nothing jumps. "large" 1120 wide and one
//              height, 86% of the window at most 1000, for a picker, a canvas, a grid or a
//              preview (canvas 2026-10-23, 5A); "page" a dialog that is a set of pages of
//              its own (settings), nearly the window: 96% of its width, at most 1440, and 92% of
//              its height (TODO 2026-11-18: settings had grown small as a large dialog).
//              The one set (approved 2026-12-19, "Dialogs, one set"), each kind by its job:
//              "question" 440 (a remove, a yes or no), "rows" 680 (a form of FormRows,
//              ui/form_rows.tsx), "chooser" 880 (a picker of words) and "tool" 1120 (TwoPane, ui/two_pane.tsx; a
//              picker of pictures is a tool's width), the last two one height, min(760px, 90vh)
// wide         a medium, large or tool dialog whose body is a grid of pictures or clips: its width
//              follows the window too, 94% of it, at most 1600; no other size takes it
// className    extra classes on the box; scrimClass on the scrim
// locked       a dialog busy with a job: neither Escape nor a click on the scrim closes it
// role         "alertdialog" for a question that must be answered
// onKey        `(event, key)` the dialog's own keys, asked before Escape; true when it took one
type WideSize = "medium" | "large" | "tool";
type Sized = { size: WideSize; wide?: boolean } | { size?: "" | "small" | "form" | "page" | "question" | "rows" | "chooser" | WideSize; wide?: false };
type DialogProps = Sized & {
  label: string;
  onClose: () => void;
  className?: string;
  scrimClass?: string;
  locked?: boolean;
  role?: "dialog" | "alertdialog";
  onKey?: ((event: KeyboardEvent, key: string) => boolean | void) | null;
  children?: ComponentChildren;
};

// Whether the dialog drawn round a header is locked, so its close is held with Escape and the scrim.
const LockedContext = createContext(false);

// Focus into the box as it opens, unless a field inside took it; back to what had it as it closes.
// The box takes `tabindex={-1}`; the full-size viewers (shared/viewer_shell.tsx) use it too.
export function useFocusInside(): { current: HTMLDivElement | null } {
  const boxRef = useRef<HTMLDivElement | null>(null);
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

// Where Enter is the focused thing's own: a button, a link, a select's box or list, a textarea, a
// field whose suggestions are open. A ComboBox with its list closed is a text field: Enter says yes.
const TAKES_ENTER = "button, a[href], select, textarea, [role=combobox][aria-expanded=true], [role=option], [role=listbox], [contenteditable]";

// Enter pressed the yes: the last filled button in the box's own foot, while it can be pressed.
function pressYes(box: HTMLElement | null, event: KeyboardEvent): boolean {
  const target = event.target as HTMLElement | null; // a key event's target is an element
  if (!box || event.defaultPrevented || event.isComposing || event.shiftKey || event.ctrlKey || event.altKey || event.metaKey) return false;
  if (target && target !== box && target.closest(TAKES_ENTER)) return false;
  const yes = [...box.querySelectorAll<HTMLButtonElement>(":scope > .dialog-footer .btn.filled")].pop();
  if (!yes || yes.disabled) return false;
  event.preventDefault();
  yes.click();
  return true;
}

// The dialog's keys: its own first (none while typing, but Escape), then Escape closes and Enter says yes.
function useDialogKeys(boxRef: { current: HTMLDivElement | null }, { onClose, locked, role, onKey }: Pick<DialogProps, "onClose" | "locked" | "role" | "onKey">): void {
  useKeys((event: KeyboardEvent, key: string) => {
    const isInField = isTyping(event);
    if (isInField && key !== "escape" && key !== "enter") return false;
    if (onKey && (!isInField || key === "escape") && onKey(event, key)) return true;
    if (key === "enter") return pressYes(boxRef.current, event);
    if (key !== "escape") return false;
    if (!locked) {
      if (role === "alertdialog") event.preventDefault();
      onClose();
    }
    return true;
  }, { modal: true, typing: true });
}

export function Dialog({ label, onClose, size = "", wide = false, className = "", scrimClass = "", locked = false, role = "dialog", onKey = null, children }: DialogProps): JSX.Element {
  const boxRef = useFocusInside();
  useDialogKeys(boxRef, { onClose, locked, role, onKey });
  return (
    <div class={"dialog-scrim" + (scrimClass ? " " + scrimClass : "")}
      onClick={(event) => event.target === event.currentTarget && !locked && onClose()}>
      <div ref={boxRef} tabindex={-1} class={"dialog " + (size || "small") + (wide ? " wide" : "") + (className ? " " + className : "")} role={role} aria-label={label}>
        <LockedContext.Provider value={locked}>{children}</LockedContext.Provider>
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

// The dialog's title row with its close button, held while its `Dialog` is `locked` (or while
// `disabled`, for a close held for another reason);
// `step` is a quieter line after the title ("1 of 2 · choose a picture"); `children` sit between
// the title and the close button (a view switch, a row of rounds; a `.grow` among them places them);
// `closeTitle` says more than "close" where closing does something.
export function DialogHeader({ title, step, onClose, disabled = false, closeTitle = t("close"), children }: DialogHeaderProps): JSX.Element {
  const locked = useContext(LockedContext);
  return (
    <div class="dialog-header">
      <span>{title}{step && <span class="dsc-step">{step}</span>}</span>
      {children}
      <button type="button" class="icon-btn" title={closeTitle} aria-label={closeTitle} disabled={disabled || locked} onClick={onClose}><IconX size="md" /></button>
    </div>
  );
}
