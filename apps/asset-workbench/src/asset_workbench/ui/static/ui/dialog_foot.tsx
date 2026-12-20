// A dialog's foot (approved 2026-12-19, "Dialogs, one set"): the outcome sentence on the left, what
// pressing the commit leaves behind ("a new set · deer-walk stays as it is", "frees 847 KB"), then
// cancel, at most one tonal second way, and the commit last: filled, named with what it does and
// its count ("remove 3 versions", "make deer-walk-left"), red when it removes. "cannot be undone"
// stands once, here, after the outcome (`undone`), never again in the body. No key hints.
//
// The head that goes with it is `DialogHeader` (ui/dialog.tsx): the title is the verb and the thing
// by name ("mirror deer-walk"), or the question ("remove Moss Imp?"); no subtitle.
//
//   outcome     the sentence on the left; "" leaves the place empty (the buttons stay right)
//   undone      adds "cannot be undone" to it; words in its place where a thing comes back otherwise
//   cancelLabel "close" where nothing is committed
//   second      the one tonal other way: { label, onClick, disabled }
//   commit      the commit's words; `danger` draws it red; `busy` holds it and says `busyLabel`, and
//               locks the dialog round it (Escape, ×, the scrim and cancel held: ui/dialog.tsx)
//   commitSlot  a save split button (SaveSplitButton) drawn in place of `commit`: the one commit
//               that is not a plain button
//   commitRef   the commit button, for a question that focuses it as it opens

import type { ComponentChildren, JSX, Ref } from "preact";
import { Fragment } from "../vendor/preact.module.js";
import { t } from "../lib/i18n.js";
import { classes } from "../lib/format.js";
import { useDialogLock } from "./dialog.js";

export type SecondWay = { label: ComponentChildren; onClick: () => void; disabled?: boolean; title?: string };

type DialogFootProps = {
  outcome?: ComponentChildren;
  undone?: boolean | ComponentChildren;
  onCancel: () => void;
  cancelLabel?: ComponentChildren;
  second?: SecondWay | null;
  commit?: ComponentChildren;
  onCommit?: () => void;
  danger?: boolean;
  disabled?: boolean;
  busy?: boolean;
  busyLabel?: ComponentChildren;
  title?: string;
  commitSlot?: ComponentChildren;
  commitRef?: Ref<HTMLButtonElement>;
};

// The words on the left: the outcome, then "cannot be undone" once.
function Outcome({ outcome, undone }: Pick<DialogFootProps, "outcome" | "undone">): JSX.Element {
  const parts = [outcome, undone === true ? t("cannot be undone") : undone || null].filter((part) => part !== null && part !== undefined && part !== "");
  return <span class="hint grow dialog-outcome">{parts.map((part, at) => <Fragment key={at}>{at > 0 && " · "}{part}</Fragment>)}</span>;
}

export function DialogFoot({
  outcome = "", undone = false, onCancel, cancelLabel, second = null, commit, onCommit, danger = false,
  disabled = false, busy = false, busyLabel, title, commitSlot, commitRef,
}: DialogFootProps): JSX.Element {
  const isLocked = useDialogLock(busy);
  return (
    <div class="dialog-footer">
      <Outcome outcome={outcome} undone={undone} />
      <button type="button" class="btn text" disabled={isLocked} onClick={onCancel}>{cancelLabel ?? t("cancel")}</button>
      {second && <button type="button" class="btn tonal" title={second.title} disabled={busy || second.disabled} onClick={second.onClick}>{second.label}</button>}
      {commitSlot ?? (commit !== undefined && (
        <button type="button" ref={commitRef} class={classes("btn filled", danger && "danger")} title={title}
          disabled={disabled || busy} aria-busy={busy} onClick={onCommit}>{busy && busyLabel ? busyLabel : commit}</button>
      ))}
    </div>
  );
}
