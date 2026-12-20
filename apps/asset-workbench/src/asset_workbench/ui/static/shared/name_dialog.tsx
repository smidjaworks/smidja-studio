// One line asked for, a question of the one set (440 wide): a new name for a board, a generate tab,
// a frame set or a game (the place says which in `label`). Enter presses the yes (Dialog's rule). `onYes(name)` may return a promise; the dialog closes once it settles.
// `suggested`: `value` is a name offered, which may be kept (save as…); otherwise it is the name now, and a
// rename needs a new one.
// `children` go under the field: what the new name changes, as rename set… lists what moves.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { TextField } from "../ui/fields.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { DialogError } from "../ui/dialog_error.js";
import { useAction } from "../ui/action.js";
import { t } from "../lib/i18n.js";

type NameDialogProps = {
  title: string;
  label?: string;
  max?: number;
  value?: string;
  suggested?: boolean;
  yes: ComponentChildren;
  onYes: (name: string) => unknown;
  onClose: () => void;
  children?: ComponentChildren;
};

export function NameDialog({ title, label = t("board name"), max = 60, value = "", suggested = false, yes, onYes, onClose, children }: NameDialogProps): JSX.Element {
  const [name, setName] = useState(value);
  const { busy, problem, run } = useAction({ inline: true });
  const handleYes = () => {
    if (name.trim() && !busy) run(() => onYes(name.trim()), { onDone: (answer) => answer !== false && onClose() });
  };
  return (
    <Dialog size="question" label={title} locked={busy} onClose={onClose}>
      <DialogHeader title={title} onClose={onClose} />
      <div class="dialog-body">
        <TextField label={label} value={name} maxLength={max} autoFocus onInput={(event) => setName(event.currentTarget.value)} />
        {children}
        <DialogError error={problem} />
      </div>
      <DialogFoot onCancel={onClose} commit={yes} disabled={!name.trim() || (!suggested && name.trim() === value)} busy={busy} onCommit={handleYes} />
    </Dialog>
  );
}
