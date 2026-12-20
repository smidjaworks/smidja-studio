// "Are you sure": one question of the one set (approved 2026-12-19): a question 440 wide, the
// title the question, the foot's commit focused as it opens, so Enter answers yes (the focused
// button's own Enter, or Dialog's, which presses the foot's yes) and Esc or the scrim answers no.

import type { ComponentChildren, JSX } from "preact";
import { useLayoutEffect, useRef } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { DialogError } from "../ui/dialog_error.js";
import { useAction } from "../ui/action.js";

// The yes button of a question, focused as it shows (and again whenever `refocus` changes: a yes
// held while something is counted). Enter is then the button's own; no key handler of its own.
export function useYesFocus(refocus: unknown = null): { current: HTMLButtonElement | null } {
  const yesRef = useRef<HTMLButtonElement | null>(null);
  useLayoutEffect(() => { if (yesRef.current) yesRef.current.focus(); }, [refocus]);
  return yesRef;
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
  const yesRef = useYesFocus();
  return (
    <Dialog role="alertdialog" size="question" className="confirm-dialog" scrimClass="confirm" label={title} locked={busy} onClose={onClose}>
      <DialogHeader title={title} onClose={onClose} />
      {(body || problem) && <div class="dialog-body">{body && <span class="hint">{body}</span>}<DialogError error={problem} /></div>}
      <DialogFoot onCancel={onClose} commit={action} danger={danger} busy={busy} commitRef={yesRef} onCommit={handleYes} />
    </Dialog>
  );
}
