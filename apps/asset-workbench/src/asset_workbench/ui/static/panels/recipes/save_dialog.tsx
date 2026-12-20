// "Save as a recipe…": the plan on the place kept as a named recipe of the game (recipes canvas,
// row V: a recipe is universal and has its own name; a run names its recipe).

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { DialogFoot } from "../../ui/dialog_foot.js";
import { TextField } from "../../ui/fields.js";
import { useAction } from "../../ui/action.js";
import { t, tn } from "../../lib/i18n.js";
import type { PlanStep, Recipe } from "./model.js";

type SaveRecipeDialogProps = { steps: PlanStep[]; suggested: string; onSaved: (recipe: Recipe) => void; onClose: () => void };

export function SaveRecipeDialog({ steps, suggested, onSaved, onClose }: SaveRecipeDialogProps): JSX.Element {
  const [name, setName] = useState(suggested);
  const { busy: isBusy, problem, run } = useAction({ inline: true });
  // Enter presses the foot's save (Dialog), only while there is a name; run keeps it to once.
  const save = () => run(() => api.recipes.save({ name: name.trim(), takes: "board", steps }), { onDone: (answer) => onSaved(answer.recipe) });
  return (
    <Dialog label={t("save as a recipe")} size="question" onClose={onClose} locked={isBusy}>
      <DialogHeader title={t("save as a recipe")} onClose={onClose} />
      <div class="dialog-body">
        <TextField label={t("name")} value={name} onInput={(event) => setName((event.target as HTMLInputElement).value)} autoFocus maxLength={80} />
        <DialogError error={problem} />
      </div>
      <DialogFoot outcome={tn(steps.length, "{n} step, made on a board or a group of it", "{n} steps, made on a board or a group of it")}
        onCancel={onClose} commit={t("save the recipe")} disabled={!name.trim()} busy={isBusy} onCommit={save} />
    </Dialog>
  );
}
