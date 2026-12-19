// The one way anything is removed (canvas 2026-10-24, 1A; a question of the one set, approved
// 2026-12-19, D4 D5): a question 440 wide whose title is the question ("remove Moss Imp?"), what
// goes with it as a table when anything else goes, what stays, and a filled red commit that names
// what goes ("remove Moss Imp", "remove “anim”") and has the focus, so Enter removes and Esc keeps.
// "cannot be undone" stands once, in the foot (ui/dialog_foot.tsx); no key hints. Every kind asks
// it the same way, from its ⋯ menu's "remove…", a drawer's red "remove…", Del on a focused card or
// a selection bar.
//
//   what      the name ("deer-walk", "the stored key") or, for many, "3 frame sets"
//   kind      the noun on the button: "remove set", "remove level"; `action` replaces the whole label
//   goes      `[label, count]` rows that go along; null while they are still counted (the button
//             waits), left out when only the thing itself goes
//   lead      the line over the table ("Goes with it (4 KB):")
//   used      what uses it and is left without it: `[name]` or `[kind, count]` rows under a warning
//             line (`usedLead`); null while it is asked (the button waits), nothing is drawn when
//             nothing uses it. Removing stays allowed
//   stays     what is not touched, in a sentence or two
//   outcome   the foot's sentence before "cannot be undone" ("frees 847 KB")
//   undone    the foot's last words, "cannot be undone"; a thing that can be brought back says how
//             (a board)
//   children  what to remove, when the person chooses among them, after the lead and the table
//   disabled  holds the red button (nothing chosen)
//   confirm   draws the red button itself, given what pressing it does, whether it is held and
//             whether it is busy: a removal saved as a version puts edit's SaveSplitButton there
//   onConfirm may return a promise; the dialog closes once it settles to anything but false

import type { ComponentChildren, JSX } from "preact";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { DialogError } from "../ui/dialog_error.js";
import { useAction } from "../ui/action.js";
import { t } from "../lib/i18n.js";
import { useEnterAnswers } from "./confirm.js";

// A row of what goes along: its label and how many.
export type GoesRow = [ComponentChildren, number | string];
// A row of what uses it: a name ("character Fox (portrait)"), or a kind and how many.
export type UsedRow = readonly [ComponentChildren, (number | string)?];

type RemoveDialogProps = {
  what?: ComponentChildren;
  kind?: ComponentChildren;
  action?: ComponentChildren;
  title?: string;
  goes?: ReadonlyArray<GoesRow> | null;
  lead?: ComponentChildren;
  used?: ReadonlyArray<UsedRow> | null;
  usedLead?: ComponentChildren;
  stays?: ComponentChildren;
  outcome?: ComponentChildren;
  undone?: boolean | ComponentChildren;
  children?: ComponentChildren;
  disabled?: boolean;
  confirm?: (yes: ConfirmSlot) => ComponentChildren;
  onConfirm: () => unknown;
  onClose: () => void;
};

// What a drawn red button is handed.
export type ConfirmSlot = { onClick: () => void; disabled: boolean; busy: boolean };

// The table of what goes with it; "counting…" while `goes` is null.
function GoesTable({ goes }: { goes: ReadonlyArray<GoesRow> | null }): JSX.Element {
  return (
    <table class="remove-counts" aria-label={t("what goes with it")}>
      <tbody>
        {goes === null
          ? <tr><td class="hint">{t("counting…")}</td><td></td></tr>
          : goes.map(([label, count]) => <tr key={String(label)}><td>{label}</td><td class="num">{count}</td></tr>)}
      </tbody>
    </table>
  );
}

// What uses the thing, under a line in the warning colour: it is left without it.
function UsedTable({ used, lead }: { used: ReadonlyArray<UsedRow>; lead: ComponentChildren }): JSX.Element {
  return (
    <>
      <p class="remove-used-lead">{lead}</p>
      <table class="remove-counts remove-used" aria-label={t("what uses it")}>
        <tbody>
          {used.map(([label, count]) => <tr key={String(label)}><td>{label}</td><td class="num">{count ?? ""}</td></tr>)}
        </tbody>
      </table>
    </>
  );
}

export function RemoveDialog({
  what, kind, action, title, goes, lead = t("Goes with it:"), used, usedLead = t("Still used, and left without it:"), stays, outcome = "",
  undone = true, children, disabled = false, confirm, onConfirm, onClose,
}: RemoveDialogProps): JSX.Element {
  const { busy, problem, run } = useAction({ inline: true });
  const isCounting = goes === null || used === null || disabled;
  const handleYes = () => { if (!isCounting) run(onConfirm, { onDone: (answer) => answer !== false && onClose() }); };
  const { yesRef, handleKey } = useEnterAnswers("remove-dialog", handleYes, isCounting);
  const heading = title || t("remove {what}?", { what });
  return (
    <Dialog role="alertdialog" size="question" className="confirm-dialog remove-dialog" scrimClass="confirm" label={heading}
      locked={busy} onClose={onClose} onKey={handleKey}>
      <DialogHeader title={heading} onClose={onClose} />
      <div class="dialog-body remove-body">
        {goes !== undefined && <><p>{lead}</p><GoesTable goes={goes} /></>}
        {children}
        {used === null && goes !== null && !disabled && <p class="hint">{t("counting…")}</p>}
        {used && used.length > 0 && <UsedTable used={used} lead={usedLead} />}
        {stays && <p class="hint">{stays}</p>}
        <DialogError error={problem} />
      </div>
      <DialogFoot outcome={outcome} undone={undone} onCancel={onClose}
        commitSlot={confirm ? confirm({ onClick: handleYes, disabled: busy || isCounting, busy }) : undefined}
        commit={action || t("remove {kind}", { kind })} danger commitRef={yesRef} disabled={isCounting} busy={busy}
        busyLabel={t("removing…")} onCommit={handleYes} />
    </Dialog>
  );
}
