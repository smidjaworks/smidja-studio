// The recipes place's head (recipes canvas, V2; 4A3 of 2026-11-10): on a run's tab, the run (its name
// says the group it is made on), its number, when it started and its buttons at the right of the
// second line; on the new run's tab, which recipe, what the run is made on (a board, or a group on
// it) and its buttons. Which run is shown, and its state, is the tab's.

import type { JSX } from "preact";
import { PageHead } from "../../ui/page_head.js";
import { SelectBox } from "../../ui/select.js";
import { MenuButton } from "../../ui/menus.js";
import { placeItem } from "../../lib/route.js";
import { t, tc, tw } from "../../lib/i18n.js";
import { timeText } from "../../lib/format.js";
import { canRunAgain, isCutOff, isLive, isWaiting, runNumber, stateText } from "./model.js";
import type { Recipe, Run, RunTarget } from "./model.js";
import type { Group } from "./board_scope.js";

// A select's row as a value and its words.
type Pair = [string, string];

// The recipe list's first row: back to the start page.
const START = "start";

type HeadProps = {
  recipes: Recipe[];
  recipe: Recipe | null;
  runs: Run[];
  run: Run | null;
  groups: Group[];
  target: RunTarget;
  onRecipe: (id: string) => void;
  onStartOver: () => void;
  onTarget: (target: RunTarget) => void;
  onStart: () => void;
  onStop: () => void;
  // Let the held line go on: the run that was cut off goes first.
  onResume: () => void;
  // A run that failed or was stopped, run again: a new run of its plan.
  onAgain: () => void;
  // An action on the run asked and not answered yet: its buttons wait.
  isBusy: boolean;
  // A plan the planner wrote (or one changed by hand), not a recipe's own yet.
  draft: boolean;
  onRunPlan: () => void;
  onSave: () => void;
  // After a run: the recipes that take what it gave (a kept clip), to run on it.
  then: Recipe[];
  onThen: (recipe: Recipe) => void;
};

export function RecipesHead(props: HeadProps): JSX.Element {
  const { recipes, recipe, runs, run, groups, target, onRecipe, onStartOver, onTarget, draft } = props;
  const kept = recipe?.builtin ? t("built in") : recipe ? t("yours") : "";
  if (run) {
    return (
      <PageHead title={run.label} count={t("run {n}", { n: runNumber(runs, run) })} hint={kept} place={placeItem("recipes")}>
        <span class="hint">{t("started {when}", { when: timeText(run.started_at ?? run.asked_at) })}{run.error ? ` · ${stateText(run.state)}: ${run.error}` : ""}</span>
        <span class="grow"></span>
        {runButtons(props)}
      </PageHead>
    );
  }
  return (
    <PageHead title={<SelectBox variant="chip" label={t("recipe")} value={recipe?.id ?? ""} placeholder={t("a plan")} options={recipeChoices(recipes)}
      onChange={(event) => { const id = (event.target as HTMLSelectElement).value; if (id === START) onStartOver(); else onRecipe(id); }} />}
      hint={draft ? t("planned") : kept} place={placeItem("recipes")}>
      {(recipe?.takes === "board" || (!recipe && draft)) && <MadeOn groups={groups} target={target} onTarget={onTarget} />}
      {recipe && recipe.takes !== "board" && <span class="hint">{t("runs from {what}", { what: tw(recipe.takes) })}</span>}
      <span class="grow"></span>
      {runButtons(props)}
    </PageHead>
  );
}

// The run's buttons, by where it is: stop it while it goes or waits for you (and resume it when
// it was cut off), run it again once it failed or was stopped, then… once done, run the plan or
// the recipe before one; each waits while an action is on its way.
function runButtons({ recipe, run, isBusy, onStart, onStop, onResume, onAgain, draft, onRunPlan, onSave, then, onThen }: HeadProps): JSX.Element | null {
  if (run && isCutOff(run)) {
    return <><button type="button" class="btn text small" disabled={isBusy} onClick={onStop}>{t("stop the run")}</button>
      <button type="button" class="btn filled small" disabled={isBusy} aria-busy={isBusy} title={t("let the recipes line go on; this run goes first, from the step it was on")} onClick={onResume}>{t("resume")}</button></>;
  }
  if (run && (isLive(run) || isWaiting(run))) return <button type="button" class="btn tonal small" disabled={isBusy} onClick={onStop}>{t("stop the run")}</button>;
  if (run && canRunAgain(run)) {
    return <button type="button" class="btn tonal small" disabled={isBusy} title={t("a new run of the same plan, from its first step")} onClick={onAgain}>{t("run again")}</button>;
  }
  if (run?.state === "done" && then.length > 0) {
    return <MenuButton label={t("then…")} title={t("run another recipe on what this one made")} items={then.map((r) => ({ id: r.id, label: r.name }))} disabled={isBusy}
      onPick={(id) => { const picked = then.find((r) => r.id === id); if (picked) onThen(picked); }} caret />;
  }
  if (!run && draft) {
    return <><button type="button" class="btn text small" disabled={isBusy} onClick={onSave}>{t("save as a recipe…")}</button>
      <button type="button" class="btn filled small" disabled={isBusy} aria-busy={isBusy} onClick={onRunPlan}>{t("run the plan")}</button></>;
  }
  if (!run && recipe?.takes === "board") return <button type="button" class="btn filled small" disabled={isBusy} aria-busy={isBusy} onClick={onStart}>{t("run the recipe")}</button>;
  return null;
}

// The recipes by where they come from, after "start over".
function recipeChoices(recipes: Recipe[]) {
  return [
    { value: START, label: t("start over"), detail: t("the recipes' start page"), action: true },
    ...recipes.map((r) => ({ value: r.id, label: r.name, group: r.builtin ? t("built in") : t("yours") })),
  ];
}

type MadeOnProps = { groups: Group[]; target: RunTarget; onTarget: (target: RunTarget) => void };

// What the next run, or the plan, is made on: the whole board or one of its groups.
export function MadeOn({ groups, target, onTarget }: MadeOnProps): JSX.Element {
  return <SelectBox label={t("made on")} value={target.group ?? ""} options={[["", tc("recipes", "the whole board")], ...groups.map((g): Pair => [g.id, g.name])]}
    onChange={(event) => onTarget({ ...target, group: (event.target as HTMLSelectElement).value || null })} />;
}
