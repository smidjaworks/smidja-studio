// The note while the game's recipes line is held: after a restart it opens paused when a run was
// cut off or others were waiting, and it pauses itself when a run's step finds ComfyUI not
// answering, so no run (and no refine loop, which runs on the same line) starts until the
// person says so. It is the render line's note (held_note.tsx), drawn over the
// project's steps and over the recipes place; it reads the line itself (shared/recipe_runs.ts).

import type { JSX } from "preact";
import * as api from "../lib/api.js";
import { t, tn } from "../lib/i18n.js";
import { heldRuns, useRecipeRuns } from "../shared/recipe_runs.js";
import { heldOf } from "../state/progress.js";
import type { RenderLine } from "../state/progress.js";
import { HeldLineNote } from "./held_note.js";

type Run = Schema<"RecipeRun">;

// The note only has to see the line held and let go; it reads it less often than the recipes place.
const LIVE_MS = 2500;

// What the note says after "Recipes are paused:".
function heldText({ leftOver, cutOff, isRestart, isComfy }: ReturnType<typeof heldRuns>): string {
  if (!isRestart && !isComfy) return tn(leftOver.length, "the line was paused, and {n} run is waiting.", "the line was paused, and {n} runs are waiting.");
  const others = leftOver.length - (cutOff ? 1 : 0);
  const rest = others > 0
    ? (cutOff ? tn(others, ", and {n} run is waiting", ", and {n} runs are waiting") : tn(others, ": {n} run is waiting", ": {n} runs are waiting"))
    : "";
  return isComfy ? `${comfyText(cutOff)}${rest}. ${t("Start ComfyUI again, then resume.")}` : `${restartText(cutOff)}${rest}.`;
}

const restartText = (cutOff: Run | undefined): string => (cutOff
  ? t("the workbench restarted in the middle of the run {name}, which goes on from the step it was on", { name: cutOff.label })
  : t("the workbench restarted with runs in its line"));

const comfyText = (cutOff: Run | undefined): string => (cutOff
  ? t("ComfyUI was not reachable for the run {name}, which goes on from the step it was on", { name: cutOff.label })
  : t("ComfyUI was not reachable"));

// `isOn`: whether the note's places are shown (it reads nothing otherwise); `renderLine` says
// whether rendering is held too, which a run that renders also waits for.
type RecipeHeldNoteProps = { isOn: boolean; renderLine: { line: RenderLine | null } };

export function RecipeHeldNote({ isOn, renderLine }: RecipeHeldNoteProps): JSX.Element | null {
  const { runs, hold, reload } = useRecipeRuns({ isOn, liveMs: LIVE_MS });
  const held = heldRuns(runs, hold);
  if (!isOn || held.leftOver.length === 0) return null;
  const isRenderHeld = heldOf(renderLine.line).leftOver.length > 0;
  const stopAll = () => Promise.all(held.leftOver.map((run) => api.recipes.stop(run.id))).finally(reload);
  return (
    <HeldLineNote className="recipe-line" title={t("Recipes are paused:")} onResume={() => api.recipes.resume().then(reload)} onClear={stopAll}>
      {heldText(held)}{isRenderHeld ? " " + t("Rendering is paused too, and a run that renders waits for it: resume both.") : ""}
    </HeldLineNote>
  );
}
