// The jobs bar's rows for the recipes line (shared/recipe_runs.ts) and for a line that is held:
// a run going with the step it is on, a run waiting its turn, a run parked for the person, and
// the render line or the recipes line paused after a restart (the held notes' resume, here too).

import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { percentOf } from "../../lib/format.js";
import { heldOf } from "../../state/progress_model.js";
import type { JobState } from "../../state/progress_context.js";
import { heldRuns } from "../../shared/recipe_runs.js";
import type { LineHold } from "../../shared/recipe_runs.js";
import type { RecipeLine } from "./recipe_line.js";
import { parkedDetail } from "../../shared/run_ask.js";
import { progressOf, stepLabel } from "../recipes/model.js";
import type { Run } from "../recipes/model.js";
import { placeText, rowOf } from "./rows.js";
import type { JobRow, RowButton } from "./rows.js";

// What a run's buttons ask: its tab in the recipes place (null while that place is switched off:
// the run is still listed, and can be stopped), and the server (a refusal is said).
export type RunAsks = { open: ((id: string) => void) | null; ask: (what: () => Promise<unknown>) => void };

// The button that opens a run in its place, while there is one to open it in.
const opener = (label: string, run: Run, asks: RunAsks, look?: RowButton["look"]): RowButton[] => {
  const open = asks.open;
  return open ? [{ label, look, isOpener: true, onClick: () => open(run.id) }] : [];
};

const stopButton = (run: Run, asks: RunAsks): RowButton =>
  ({ label: t("stop"), title: t("stop the run; what its steps made stays"), onClick: () => asks.ask(() => api.recipes.stop(run.id)) });

// A run a refine loop owns is the loop's: its own session shows it, and stops it.
const isOwned = (run: Run): boolean => !!(run.body as { owner?: string | null }).owner;

const titleOf = (run: Run): string => t("recipe · {name}", { name: run.label });
const startOf = (iso: string | null | undefined): number | null => (iso ? Date.parse(iso) : null);

// A run walking its steps: the step it is on, how long it has run, open and stop.
function goingRow(run: Run, asks: RunAsks): JobRow {
  const { done, total, at } = progressOf(run);
  const step = at ? t("step {n} / {total}: {step}", { n: Math.min(done + 1, total), total, step: stepLabel(undefined, at.step) }) : "";
  return rowOf({
    key: "run:" + run.id, group: "running", tone: "running", kind: "recipe", title: titleOf(run), line: [t("recipes line"), step].filter(Boolean).join(" · "),
    since: startOf(run.started_at), bar: total ? percentOf(done, total) : "moving",
    buttons: [...opener(t("open the run →"), run, asks), stopButton(run, asks)],
  });
}

// A run that has not started (or was cut off, by a restart or by ComfyUI not answering): its
// place in line or what cut it off, and off the line.
function waitingRow(run: Run, place: number, hold: LineHold, asks: RunAsks): JobRow {
  const isCutOff = run.state === "interrupted";
  const where = isCutOff && hold.reason === "comfy" ? t("ComfyUI was not reachable") : placeText(place, isCutOff);
  return rowOf({
    key: "run:" + run.id, group: "waiting", tone: "waiting", kind: "recipe", title: titleOf(run),
    line: [t("recipes line"), where].join(" · "),
    buttons: [{ label: t("take it off"), title: t("off the line; nothing of it is made"), onClick: () => asks.ask(() => api.recipes.stop(run.id)) }],
  });
}

// A run parked at a step: why it waits, and the button that opens it where it is answered; with
// the recipes place off there is nowhere to answer it, and the row stops it.
function parkedRow(run: Run, asks: RunAsks): JobRow {
  const answer = opener(t("answer…"), run, asks, "tonal");
  return rowOf({
    key: "run:" + run.id, group: "you", tone: "held", kind: "recipe", title: titleOf(run), line: parkedDetail(run),
    buttons: answer.length ? answer : [stopButton(run, asks)],
  });
}

export function recipeRows(runs: ReadonlyArray<Run>, hold: LineHold, asks: RunAsks): JobRow[] {
  const waiting = runs.filter((run) => run.state === "waiting");
  return runs.flatMap((run) => {
    if (isOwned(run)) return [];
    if (run.state === "running") return [goingRow(run, asks)];
    if (run.state === "waiting" || run.state === "interrupted") return [waitingRow(run, waiting.indexOf(run) + 1, hold, asks)];
    return run.state === "parked" ? [parkedRow(run, asks)] : [];
  });
}

// A held line's two buttons, as its note has them (app/held_note.tsx).
function heldButtons(resume: () => Promise<unknown>, clear: () => Promise<unknown>, asks: RunAsks): RowButton[] {
  return [
    { label: t("resume"), look: "tonal", title: t("carry on, in the order they were asked for"), onClick: () => asks.ask(resume) },
    { label: t("clear the line"), title: t("take them off the line"), onClick: () => asks.ask(clear) },
  ];
}

// The render line and the recipes line held, after a restart or by ComfyUI going quiet: each
// waits for the person's resume.
export function heldRows(state: JobState, recipes: RecipeLine, asks: RunAsks): JobRow[] {
  const renders = heldOf(state.line);
  const runs = heldRuns(recipes.runs, recipes.hold);
  const rows: JobRow[] = [];
  if (renders.leftOver.length) {
    const why = renders.heldBy === "comfy" ? t("ComfyUI was not reachable") : t("the workbench restarted");
    rows.push(rowOf({
      key: "held:renders", group: "you", tone: "held", kind: "render", title: t("rendering is paused"),
      line: [why, tn(renders.leftOver.length, "{n} render waits", "{n} renders wait")].join(" · "),
      buttons: heldButtons(state.renders.resume, state.renders.clear, asks),
    }));
  }
  if (runs.leftOver.length) {
    const stopAll = () => Promise.all(runs.leftOver.map((run) => api.recipes.stop(run.id))).finally(recipes.reload);
    rows.push(rowOf({
      key: "held:recipes", group: "you", tone: "held", kind: "recipe", title: t("recipes are paused"),
      line: [runs.isRestart ? t("the workbench restarted") : runs.isComfy ? t("ComfyUI was not reachable") : t("the line was paused"), tn(runs.leftOver.length, "{n} run waits", "{n} runs wait")].join(" · "),
      buttons: heldButtons(() => api.recipes.resume().then(recipes.reload), stopAll, asks),
    }));
  }
  return rows;
}
