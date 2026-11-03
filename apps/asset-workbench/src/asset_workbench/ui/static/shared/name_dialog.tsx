// One line asked for: a new name for a board or a generate tab (the place says which in
// `label`). `onYes(name)` may return a promise; the dialog closes once it settles.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { TextField } from "../ui/fields.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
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
};

export function NameDialog({ title, label = t("board name"), max = 60, value = "", yes, onYes, onClose }: NameDialogProps): JSX.Element {
  const [name, setName] = useState(value);
  const { busy, run } = useAction();
  const handleYes = () => {
    if (name.trim() && !busy) run(() => onYes(name.trim()), { onDone: (answer) => answer !== false && onClose() });
  };
  return (
    <Dialog label={title} locked={busy} onClose={onClose}>
      <DialogHeader title={title} disabled={busy} onClose={onClose} />
      <div class="dialog-body">
        <TextField label={label} value={name} maxLength={max} autoFocus onInput={(event) => setName(event.currentTarget.value)} onEnter={handleYes} />
      </div>
      <div class="dialog-footer">
        <button type="button" class="btn text" disabled={busy} onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={busy || !name.trim()} onClick={handleYes}>{busy ? "…" : yes}</button>
      </div>
    </Dialog>
  );
}
