// "Are you sure": one question before something that cannot be undone. Enter
// answers yes (the yes button has the focus), Esc or the scrim answers no.

import type { ComponentChildren, JSX } from "preact";
import { useLayoutEffect, useRef } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { useAction } from "../ui/action.js";
import { t } from "../lib/i18n.js";

// The yes button of a question, focused as it shows (and again whenever `refocus` changes), and
// the dialog's `onKey`: Enter presses the focused button inside `.{boxClass}`, else `answer()`.
// The dialog is modal, so nothing under the question (a grid, the viewer) hears a key while it
// is open. The listener reads the newest `answer`, so a caller passing fresh arrows is fine.
export function useEnterAnswers(boxClass: string, answer: () => void, refocus: unknown = null) {
  const yesRef = useRef<HTMLButtonElement | null>(null);
  const latestAnswer = useRef(answer);
  latestAnswer.current = answer;
  useLayoutEffect(() => { if (yesRef.current) yesRef.current.focus(); }, [refocus]);
  const handleKey = (event: KeyboardEvent, key: string): boolean => {
    if (key !== "enter") return false;
    event.preventDefault();
    const focused = document.activeElement as HTMLElement | null;
    if (focused && focused.closest("." + boxClass) && focused.tagName === "BUTTON") focused.click();
    else latestAnswer.current();
    return true;
  };
  return { yesRef, handleKey };
}

type ConfirmDialogProps = {
  title: string;
  body?: ComponentChildren;
  action: ComponentChildren;
  danger?: boolean;
  onConfirm: () => unknown;
  onClose: () => void;
};

// `onConfirm` may return a promise; the dialog closes once it settles to anything but false.
// `danger` draws the yes red, for a question that destroys something (a remove is a RemoveDialog);
// a reset or any other question keeps the filled yes.
export function ConfirmDialog({ title, body, action, danger = false, onConfirm, onClose }: ConfirmDialogProps): JSX.Element {
  const { busy, problem, run } = useAction({ inline: true });
  const handleYes = () => run(onConfirm, { onDone: (answer) => answer !== false && onClose() });
  const { yesRef, handleKey } = useEnterAnswers("confirm-dialog", handleYes);
  return (
    <Dialog role="alertdialog" className="confirm-dialog" scrimClass="confirm" label={title} locked={busy} onClose={onClose} onKey={handleKey}>
      <DialogHeader title={title} onClose={onClose} />
      {(body || problem) && <div class="dialog-body">{body && <span class="hint">{body}</span>}<DialogError error={problem} /></div>}
      <div class="dialog-footer">
        <button class="btn text" onClick={onClose}>{t("cancel")}</button>
        <button class={"btn filled" + (danger ? " danger" : "")} ref={yesRef} disabled={busy} onClick={handleYes}>{action}</button>
      </div>
    </Dialog>
  );
}
