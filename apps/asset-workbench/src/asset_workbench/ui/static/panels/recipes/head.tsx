// The recipes place's head (recipes canvas, V2): which recipe, which of its runs (or the next
// one), what the next run is made on (a board, or a group on it), and the run's buttons.

import type { JSX } from "preact";
import { PageHead } from "../../ui/page_head.js";
import { SelectBox } from "../../ui/select.js";
import { MenuButton } from "../../ui/menus.js";
import { placeItem } from "../../lib/route.js";
import { t, tn, tw } from "../../lib/i18n.js";
import { isLive } from "./model.js";
import type { Recipe, Run, RunTarget } from "./model.js";
import type { Group } from "./board_scope.js";

// A select's row as a value and its words.
type Pair = [string, string];

const RUN_STATE: Record<string, () => string> = {
  waiting: () => t("waiting its turn"),
  running: () => t("running"),
  parked: () => t("waits for you"),
  interrupted: () => t("interrupted"),
  done: () => t("done"),
  failed: () => t("failed"),
  stopped: () => t("stopped"),
};

// A run's state in words; one the page does not know yet says itself.
const stateText = (state: string): string => (RUN_STATE[state] ? RUN_STATE[state]() : state);

const NEXT = "new";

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
  onRun: (id: string | null) => void;
  onTarget: (target: RunTarget) => void;
  onStart: () => void;
  onStop: () => void;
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
  const { recipes, recipe, runs, run, groups, target, onRecipe, onStartOver, onRun, onTarget, draft } = props;
  const runChoices: Pair[] = [[NEXT, t("a new run")], ...runs.map((r): Pair => [r.id, `${r.label} · ${stateText(r.state)}`])];
  const count = recipe ? tn(runs.length, "{n} run", "{n} runs") : "";
  return (
    <PageHead title={<SelectBox variant="chip" label={t("recipe")} value={recipe?.id ?? ""} placeholder={t("a plan")} options={recipeChoices(recipes)}
      onChange={(event) => { const id = (event.target as HTMLSelectElement).value; if (id === START) onStartOver(); else onRecipe(id); }} />}
      count={count} hint={draft ? t("planned") : recipe?.builtin ? t("built in") : recipe ? t("yours") : ""} place={placeItem("recipes")}
      aside={runButtons(props)}>
      <SelectBox label={t("run")} value={run?.id ?? NEXT} options={runChoices} onChange={(event) => { const id = (event.target as HTMLSelectElement).value; onRun(id === NEXT ? null : id); }} />
      {!run && (recipe?.takes === "board" || (!recipe && draft)) && <MadeOn groups={groups} target={target} onTarget={onTarget} />}
      {!run && recipe && recipe.takes !== "board" && <span class="hint">{t("runs from {what}", { what: tw(recipe.takes) })}</span>}
      {run && <span class="hint">{stateText(run.state)}{run.error ? ` · ${run.error}` : ""}</span>}
    </PageHead>
  );
}

// The run's buttons, by where it is: stop it while it goes, then… once done, run the plan or
// the recipe before one; each waits while an action is on its way.
function runButtons({ recipe, run, isBusy, onStart, onStop, draft, onRunPlan, onSave, then, onThen }: HeadProps): JSX.Element | null {
  if (run && isLive(run)) return <button type="button" class="btn tonal small" disabled={isBusy} onClick={onStop}>{t("stop the run")}</button>;
  if (run?.state === "done" && then.length > 0) {
    return <MenuButton label={t("then…")} title={t("run another recipe on what this one made")} items={then.map((r) => ({ id: r.id, label: r.name }))} disabled={isBusy}
      onPick={(id) => { const picked = then.find((r) => r.id === id); if (picked) onThen(picked); }} caret />;
  }
  if (!run && draft) {
    return <><button type="button" class="btn text small" disabled={isBusy} onClick={onSave}>{t("save as a recipe…")}</button>
      <button type="button" class="btn filled small" disabled={isBusy} onClick={onRunPlan}>{t("run the plan")}</button></>;
  }
  if (!run && recipe?.takes === "board") return <button type="button" class="btn filled small" disabled={isBusy} onClick={onStart}>{t("run the recipe")}</button>;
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
  return <SelectBox label={t("made on")} value={target.group ?? ""} options={[["", t("the whole board")], ...groups.map((g): Pair => [g.id, g.name])]}
    onChange={(event) => onTarget({ ...target, group: (event.target as HTMLSelectElement).value || null })} />;
}
