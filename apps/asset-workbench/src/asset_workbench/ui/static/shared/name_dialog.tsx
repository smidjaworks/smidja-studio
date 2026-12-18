// One line asked for: a new name for a board, a generate tab, a frame set or a game (the place
// says which in `label`). `onYes(name)` may return a promise; the dialog closes once it settles.
// `children` go under the field: what the new name changes, as rename set… lists what moves.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { TextField } from "../ui/fields.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { useAction } from "../ui/action.js";
import { t } from "../lib/i18n.js";

type NameDialogProps = {
  title: string;
  label?: string;
  max?: number;
  value?: string;
  yes: ComponentChildren;
  onYes: (name: string) => unknown;
  onClose: () => void;
  children?: ComponentChildren;
};

export function NameDialog({ title, label = t("board name"), max = 60, value = "", yes, onYes, onClose, children }: NameDialogProps): JSX.Element {
  const [name, setName] = useState(value);
  const { busy, problem, run } = useAction({ inline: true });
  const handleYes = () => {
    if (name.trim() && !busy) run(() => onYes(name.trim()), { onDone: (answer) => answer !== false && onClose() });
  };
  return (
    <Dialog label={title} locked={busy} onClose={onClose}>
      <DialogHeader title={title} onClose={onClose} />
      <div class="dialog-body">
        <TextField label={label} value={name} maxLength={max} autoFocus onInput={(event) => setName(event.currentTarget.value)} onEnter={handleYes} />
        {children}
        <DialogError error={problem} />
      </div>
      <div class="dialog-footer">
        <button type="button" class="btn text" disabled={busy} onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={busy || !name.trim()} aria-busy={busy} onClick={handleYes}>{yes}</button>
      </div>
    </Dialog>
  );
}
