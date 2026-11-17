// "Save as a recipe…": the plan on the place kept as a named recipe of the game (recipes canvas,
// row V: a recipe is universal and has its own name; a run names its recipe).

import type { JSX } from "preact";
import { useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { TextField } from "../../ui/fields.js";
import { errorText, t, tn } from "../../lib/i18n.js";
import type { PlanStep, Recipe } from "./model.js";

type SaveRecipeDialogProps = { steps: PlanStep[]; suggested: string; onSaved: (recipe: Recipe) => void; onClose: () => void };

export function SaveRecipeDialog({ steps, suggested, onSaved, onClose }: SaveRecipeDialogProps): JSX.Element {
  const [name, setName] = useState(suggested);
  const [failed, setFailed] = useState<string | null>(null);
  const [isBusy, setBusy] = useState(false);
  // Enter saves too, so the button's own guard is said again here: a name, and once (a ref, as a
  // second Enter may come before the dialog draws itself busy).
  const isSaving = useRef(false);
  const save = () => {
    if (isSaving.current || !name.trim()) return;
    isSaving.current = true;
    setBusy(true);
    api.recipes.save({ name: name.trim(), takes: "board", steps })
      .then((answer) => onSaved(answer.recipe))
      .catch((e) => { isSaving.current = false; setFailed(errorText(e)); setBusy(false); });
  };
  return (
    <Dialog label={t("save as a recipe")} size="small" onClose={onClose} locked={isBusy}>
      <DialogHeader title={t("save as a recipe")} step={t("the plan, by name, among the game's recipes")} disabled={isBusy} onClose={onClose} />
      <div class="dialog-body rc-save">
        <TextField label={t("name")} value={name} onInput={(event) => setName((event.target as HTMLInputElement).value)} onEnter={save} autoFocus maxLength={80} />
        <span class="hint">{tn(steps.length, "{n} step, made on a board or a group of it", "{n} steps, made on a board or a group of it")}</span>
        <DialogError error={failed} />
      </div>
      <div class="dialog-footer">
        <button type="button" class="btn text" disabled={isBusy} onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={isBusy || !name.trim()} onClick={save}>{t("save the recipe")}</button>
      </div>
    </Dialog>
  );
}
