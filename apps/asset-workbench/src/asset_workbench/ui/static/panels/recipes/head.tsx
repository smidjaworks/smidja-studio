// The recipes place's head (recipes canvas, V2): which recipe, which of its runs (or the next
// one), what the next run is made on (a board, or a group on it), and the run's buttons.

import type { JSX } from "preact";
import { PageHead } from "../../ui/page_head.js";
import { SelectBox } from "../../ui/select.js";
import { MenuButton } from "../../ui/menus.js";
import { placeItem } from "../../lib/route.js";
import { t, tn, tw } from "../../lib/i18n.js";
import { isLive } from "./model.js";
import type { Recipe, Run } from "./model.js";
import type { Group } from "./board_scope.js";


type Choice = [string, string];

export type RunTarget = { board: string | null; group: string | null; render?: string | null };

const RUN_STATE: Record<string, () => string> = {
  waiting: () => t("waiting its turn"),
  running: () => t("running"),
  parked: () => t("waits for you"),
  interrupted: () => t("interrupted"),
  done: () => t("done"),
  failed: () => t("failed"),
  stopped: () => t("stopped"),
};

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
  // A plan the planner wrote (or one changed by hand), not a recipe's own yet.
  draft: boolean;
  onRunPlan: () => void;
  onSave: () => void;
  // After a run: the recipes that take what it gave (a kept clip), to run on it.
  then: Recipe[];
  onThen: (recipe: Recipe) => void;
};

export function RecipesHead({ recipes, recipe, runs, run, groups, target, onRecipe, onStartOver, onRun, onTarget, onStart, onStop, draft, onRunPlan, onSave, then, onThen }: HeadProps): JSX.Element {
  const runChoices: Choice[] = [[NEXT, t("a new run…")], ...runs.map((r): Choice => [r.id, `${r.label} · ${(RUN_STATE[r.state] || RUN_STATE.done)()}`])];
  const count = recipe ? tn(runs.length, "{n} run", "{n} runs") : "";
  return (
    <PageHead title={<SelectBox variant="chip" label={t("recipe")} value={recipe?.id ?? ""} placeholder={t("a plan")} options={recipeChoices(recipes)}
      onChange={(event) => { const id = (event.target as HTMLSelectElement).value; if (id === START) onStartOver(); else onRecipe(id); }} />}
      count={count} hint={draft ? t("planned") : recipe?.builtin ? t("built in") : recipe ? t("yours") : ""} place={placeItem("recipes")}
      aside={run && isLive(run) ? <button type="button" class="btn tonal small" onClick={onStop}>{t("stop the run")}</button>
        : run?.state === "done" && then.length > 0 ? <MenuButton label={t("then…")} title={t("run another recipe on what this one made")} items={then.map((r) => ({ id: r.id, label: r.name }))} onPick={(id) => { const picked = then.find((r) => r.id === id); if (picked) onThen(picked); }} caret />
        : !run && draft ? <><button type="button" class="btn text small" onClick={onSave}>{t("save as a recipe…")}</button><button type="button" class="btn filled small" onClick={onRunPlan}>{t("run the plan")}</button></>
        : !run && recipe?.takes === "board" ? <button type="button" class="btn filled small" onClick={onStart}>{t("run the recipe")}</button> : null}>
      <SelectBox label={t("the run")} value={run?.id ?? NEXT} options={runChoices} onChange={(event) => { const id = (event.target as HTMLSelectElement).value; onRun(id === NEXT ? null : id); }} />
      {!run && (recipe?.takes === "board" || (!recipe && draft)) && <MadeOn groups={groups} target={target} onTarget={onTarget} />}
      {!run && recipe && recipe.takes !== "board" && <span class="hint">{t("runs from {what}", { what: tw(recipe.takes) })}</span>}
      {run && <span class="hint">{(RUN_STATE[run.state] || RUN_STATE.done)()}{run.error ? ` · ${run.error}` : ""}</span>}
    </PageHead>
  );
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
  return <SelectBox label={t("made on")} value={target.group ?? ""} options={[["", t("the whole board")], ...groups.map((g): Choice => [g.id, g.name])]}
    onChange={(event) => onTarget({ ...target, group: (event.target as HTMLSelectElement).value || null })} />;
}
