// The modal shell every dialog shares: the scrim (a press that begins and ends on it closes), the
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
import { useContext, useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { InsideModal, isTyping, useKeys } from "../lib/keys.js";
import { classes } from "../lib/format.js";
import { useSelfPress } from "../lib/hooks.js";
import { useFocusInAndBack } from "./focus_back.js";
import { IconButton } from "./icon_button.js";
import { IconX } from "./icons.js";
import { t } from "../lib/i18n.js";

// label        the accessible name (and what tests find the dialog by)
// size         the one set (approved 2026-12-19, "Dialogs, one set"), each kind by its job: "question"
//              440 (a remove, a yes or no, a name), "rows" 680 (a form of FormRows, ui/form_rows.tsx),
//              both as tall as they need up to min(760px, 90vh), the body scrolling past it;
//              "chooser" 880 (a picker of words, a list) and "tool" 1120 (TwoPane, ui/two_pane.tsx; a
//              picker of pictures is a tool's width), both one height, min(760px, 90vh), on every tab
//              and step. "page" is settings' alone: 96% of the window's width, at most 1440, and 92%
//              of its height. None: the palette, review and compare, which size themselves
// wide         a chooser or a tool whose body is a grid of pictures or clips: its width follows the
//              window too, 94% of it, at most 1600; no other size takes it
// className    extra classes on the box; scrimClass on the scrim
// locked       a dialog busy with a job: neither Escape, × nor a click on the scrim closes it. A
//              `DialogFoot` that is `busy` locks its dialog too, so a caller says it once, on the foot
// role         "alertdialog" for a question that must be answered
// onKey        `(event, key)` the dialog's own keys, asked before Escape; true when it took one
type WideSize = "chooser" | "tool";
type Sized = { size: WideSize; wide?: boolean } | { size?: "" | "page" | "question" | "rows" | WideSize; wide?: false };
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

// Whether the dialog drawn round a header or a foot is locked, so its close is held with Escape, ×,
// the scrim and cancel; `holdWhile` is how a busy foot locks it.
type DialogLock = { locked: boolean; holdWhile: (busy: boolean) => void };
const LockedContext = createContext<DialogLock>({ locked: false, holdWhile: () => {} });

// The lock of the dialog round the caller: a busy `DialogFoot` holds it while `busy`, and reads it.
export function useDialogLock(busy: boolean): boolean {
  const { locked, holdWhile } = useContext(LockedContext);
  useEffect(() => {
    if (!busy) return;
    holdWhile(true);
    return () => holdWhile(false);
  }, [busy]);
  return locked || busy;
}

// Focus into the box as it opens, unless a field inside took it; back to what had it as it closes
// (ui/focus_back.ts). The box takes `tabindex={-1}`; the full-size viewers (shared/viewer_shell.tsx)
// use it too.
export function useFocusInside(): { current: HTMLDivElement | null } {
  const boxRef = useRef<HTMLDivElement | null>(null);
  useFocusInAndBack(boxRef, true, { keepInside: true });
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
  const [isFootBusy, setFootBusy] = useState(false);
  const isLocked = locked || isFootBusy;
  useDialogKeys(boxRef, { onClose, locked: isLocked, role, onKey });
  const scrimPress = useSelfPress(() => { if (!isLocked) onClose(); });
  return (
    <div class={classes("dialog-scrim", scrimClass)} {...scrimPress}>
      <div ref={boxRef} tabindex={-1} class={classes("dialog", size, wide && "wide", className)} role={role} aria-label={label}>
        <InsideModal.Provider value={true}>
          <LockedContext.Provider value={{ locked: isLocked, holdWhile: setFootBusy }}>{children}</LockedContext.Provider>
        </InsideModal.Provider>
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
  const { locked } = useContext(LockedContext);
  return (
    <div class="dialog-header">
      <span>{title}{step && <span class="dsc-step">{step}</span>}</span>
      {children}
      <IconButton icon={IconX} label={closeTitle} disabled={disabled || locked} onClick={onClose} />
    </div>
  );
}
