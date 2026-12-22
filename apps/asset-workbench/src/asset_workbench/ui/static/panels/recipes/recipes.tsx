// The recipes place (recipes canvas, V2, picked 2026-11-08; its runs as tabs, 4A3 of 2026-11-10):
// the runs as tabs over the place (run_tabs.tsx), *all runs* first (all_runs.tsx); a run's tab or
// the new run's shows its steps as a strip (the shared Stepper), the chosen step's form below with
// what the run made so far beside it, and the run's buttons in the head. A recipe is a named plan
// of steps run on the server; a run is the plan on a board or one of its groups, which parks where
// a step needs you (docs/spec/sections/recipes.md). The planner band at the foot writes a plan from
// a line; it shows as the new run's draft, to run, change by hand or save as a recipe. With no run
// on the line, or a new run with nothing chosen, the place shows its start page (start.tsx).

import type { JSX } from "preact";
import { useEffect, useMemo, useRef, useState } from "../../vendor/hooks.module.js";
import { Loading } from "../../ui/empty.js";
import { Stepper } from "../stepper.js";
import { t } from "../../lib/i18n.js";
import { RecipesHead } from "./head.js";
import { countsOn, useBoardScope } from "./board_scope.js";
import { RecipesStart } from "./start.js";
import { AllRuns } from "./all_runs.js";
import { ALL, FROM_A_LINE, NEW, RecipeRunTabs, useRunTabs } from "./run_tabs.js";
import { Made, ParkedBand } from "./made.js";
import { PlannerBand, usePlanner } from "./planner.js";
import { SaveRecipeDialog } from "./save_dialog.js";
import { StepForm } from "./step_form.js";
import { answerOf, argLabel, isAt, isEndedAt, isLive, planOf, recipeOf, stepLabel, stepState, stripSteps } from "./model.js";
import type { Knobs, PlanStep, Recipe, Run, RunTarget, StepDesc, StripStep } from "./model.js";
import { useRecipes, useRunActions } from "./use_recipes.js";
import { RUN_ASK_EVENT, runAsked, takeRunAsk } from "../../shared/recipe_run_ask.js";

type RecipesPlaceProps = { onOpenTab: (id: string) => void; onAssets: () => void };

// Which tab the place is on (all runs, a run's id, or the new run), the new run's recipe, and the
// step shown; the step follows the run's progress while it runs. A draft (the planner's plan)
// stands in for the new run's recipe steps until it is run or dropped.
function useChosen(recipes: Recipe[], runs: Run[], draft: PlanStep[] | null) {
  const [view, setView] = useState<string>(ALL);
  const [recipeId, setRecipeId] = useState<string | null>(null);
  const [stepId, setStepId] = useState<string | null>(null);
  const run = runs.find((r) => r.id === view) ?? null;
  const isNew = view === NEW;
  const newRecipe = recipes.find((r) => r.id === recipeId) ?? null;
  const recipe = run ? recipes.find((r) => r.id === recipeOf(run)) ?? null : newRecipe;
  const shownSteps = run ? (run.body as { steps: Recipe["steps"] }).steps : isNew ? draft || newRecipe?.steps : null;
  const steps = useMemo(() => stripSteps(shownSteps || []), [shownSteps]);
  const states = steps.map((step) => stepState(run, step, steps));
  const followed = steps[states.findIndex((state) => isAt(state) || isEndedAt(state))] ?? null;
  const step = steps.find((s) => s.id === stepId) ?? followed ?? steps[0] ?? null;
  const show = (id: string) => { setView(id); setStepId(null); };
  useFollowGoing(runs, (going) => show(going.id));
  const setRecipe = (id: string | null) => { setRecipeId(id); show(NEW); };
  return { view: run || isNew ? view : ALL, run, recipe, newRecipe, steps, states, step, isStart: isNew && !newRecipe && !draft, show, setRecipe, setStep: setStepId };
}

// Once, when the line is first read: a run that waits for you, else one that is going, is the tab
// the place opens on.
function useFollowGoing(runs: Run[], onGoing: (run: Run) => void): void {
  const settled = useRef(false);
  useEffect(() => {
    if (settled.current || runs.length === 0) return;
    settled.current = true;
    const newest = [...runs].reverse();
    const going = newest.find((run) => run.state === "parked") ?? newest.find(isLive);
    if (going) onGoing(going);
  }, [runs]);
}

// A run asked for from outside the place (the jobs bar's *open the run →* and *answer…*,
// shared/recipe_run_ask.ts) opens in its tab once the line has it; asked again while the place
// is open, it is heard at once.
function useRunAsk(runs: Run[], openRun: (id: string) => void): void {
  const [asks, setAsks] = useState(0);
  useEffect(() => {
    const hear = (): void => setAsks((count) => count + 1);
    window.addEventListener(RUN_ASK_EVENT, hear);
    return () => window.removeEventListener(RUN_ASK_EVENT, hear);
  }, []);
  useEffect(() => {
    const id = runAsked();
    if (!id || !runs.some((run) => run.id === id)) return;
    takeRunAsk();
    openRun(id);
  }, [asks, runs]);
}

export function RecipesPlace({ onOpenTab, onAssets }: RecipesPlaceProps): JSX.Element {
  const data = useRecipes();
  const actions = useRunActions(data);
  const [draft, setDraft] = useState<PlanStep[] | null>(null);
  const chosen = useChosen(data.recipes, data.runs, draft);
  const tabs = useRunTabs(data.runs);
  const board = useBoardScope();
  const [target, setTarget] = useState<RunTarget>({ board: null, group: null });
  const planner = usePlanner(target, chosen.newRecipe?.id ?? null, (steps: PlanStep[]) => { setDraft(steps); chosen.show(NEW); });
  const openRun = (id: string) => { tabs.open(id); chosen.show(id); };
  useRunAsk(data.runs, openRun);
  if (data.loading && data.recipes.length === 0) return <Loading>{t("reading the recipes…")}</Loading>;
  const opened = (made: Run | null) => { if (made) openRun(made.id); };
  const startOver = () => { setDraft(null); chosen.setRecipe(null); };
  const isSetUp = !!chosen.newRecipe || !!draft;
  const fresh = chosen.view === NEW || isSetUp ? { name: chosen.newRecipe?.name ?? (draft ? t("a plan") : t("a new run")), sub: isSetUp ? t("a new run") : undefined } : null;
  const onClose = (ids: ReadonlyArray<string>) => {
    if (ids.includes(NEW)) startOver();
    ids.filter((id) => id !== NEW).forEach(tabs.close);
    if (ids.includes(NEW) || ids.includes(chosen.view)) chosen.show(ALL);
  };
  const isStart = chosen.isStart || (chosen.view === ALL && data.runs.length === 0);
  return (
    <div class="rc-place">
      <RecipeRunTabs runs={data.runs} tabs={tabs} recipes={data.recipes} descs={data.steps} active={chosen.view} fresh={fresh}
        onOpen={(id) => (id === ALL || id === NEW ? chosen.show(id) : openRun(id))} onClose={onClose}
        onNew={(id) => { setDraft(null); chosen.setRecipe(id === FROM_A_LINE ? null : id); }} />
      {isStart
        ? <RecipesStart recipes={data.recipes} runs={data.runs} descs={data.steps} groups={board.groups} target={target} onTarget={setTarget}
          planner={planner} onRecipe={chosen.setRecipe} failed={data.failed} onRetry={data.reloadRecipes} />
        : chosen.view === ALL
          ? <AllRuns runs={data.runs} descs={data.steps} isBusy={actions.isBusy} onOpen={openRun} onStop={actions.stop} />
          : <PlanView key={chosen.view + (chosen.recipe?.id ?? "")} data={data} actions={actions} chosen={chosen} board={board} target={target} onTarget={setTarget}
            draft={draft} setDraft={setDraft} planner={planner} opened={opened} onStartOver={startOver} onOpenTab={onOpenTab} onAssets={onAssets} />}
    </div>
  );
}

type PlanViewProps = {
  data: ReturnType<typeof useRecipes>;
  actions: ReturnType<typeof useRunActions>;
  chosen: ReturnType<typeof useChosen>;
  board: ReturnType<typeof useBoardScope>;
  target: RunTarget;
  onTarget: (target: RunTarget) => void;
  draft: PlanStep[] | null;
  setDraft: (draft: PlanStep[] | null) => void;
  planner: ReturnType<typeof usePlanner>;
  // A run an action started: its tab opens and the place shows it.
  opened: (made: Run | null) => void;
  onStartOver: () => void;
  onOpenTab: (id: string) => void;
  onAssets: () => void;
};

// A run's tab, or the new run's: the head, the strip of steps, the band while it waits for you,
// the chosen step's form and what it made, the planner band, and the save dialog.
function PlanView({ data, actions, chosen, board, target, onTarget, draft, setDraft, planner, opened, onStartOver, onOpenTab, onAssets }: PlanViewProps): JSX.Element {
  const [knobs, setKnobs] = useState<Knobs>({});
  const [stops, setStops] = useState<Record<string, boolean>>({});
  const [saving, setSaving] = useState(false);
  useEffect(() => { setStops({}); setKnobs({}); }, [draft]);
  const { recipe, run, steps, states, step } = chosen;
  const planSteps: StripStep[] = steps.map((s) => ({ ...s, stop: stops[s.id] ?? s.stop }));
  const ran = (made: Run | null) => { if (made) { setDraft(null); chosen.setRecipe(null); } opened(made); };
  const start = () => { if (recipe) actions.run(recipe, target, withStops(knobs, stops)).then(ran); };
  const planName = () => (recipe ? `${recipe.name} · ${t("planned")}` : t("a plan"));
  const runPlan = () => { if (draft) actions.runPlan(planName(), withStopsOn(draft, stops), recipe?.id ?? null).then(ran); };
  const again = () => { if (run) { const plan = planOf(run); actions.runPlan(plan.name, plan.steps, plan.recipe).then(opened); } };
  const keptClip = keptClipOf(run, steps);
  const then = keptClip ? data.recipes.filter((r) => r.takes === "clip") : [];
  const onThen = (next: Recipe) => { if (keptClip) actions.run(next, { board: null, group: null, render: keptClip }, {}).then(opened); };
  return (
    <>
      <RecipesHead recipes={data.recipes} recipe={recipe} runs={data.runs} run={run} groups={board.groups} target={target}
        onRecipe={(id) => { setDraft(null); chosen.setRecipe(id); }} onStartOver={onStartOver} onTarget={onTarget} onStart={start} onStop={() => run && actions.stop(run)} onResume={actions.resume} onAgain={again} isBusy={actions.isBusy}
        draft={!!draft && !run} onRunPlan={runPlan} onSave={() => setSaving(true)} then={then} onThen={onThen} />
      <Stepper half="make" place="recipes" steps={planSteps.map((s) => ({ id: s.id, name: stepLabel(data.steps[s.step], s.step) }))} active={step?.id ?? ""}
        done={new Set(planSteps.filter((_, i) => states[i] === "done").map((s) => s.id))} disabled={new Set()} onStep={chosen.setStep}
        attention={new Set(planSteps.filter((_, i) => states[i] === "parked").map((s) => s.id))}
        notes={Object.fromEntries(planSteps.map((s, i) => [s.id, stepNote(states[i], s, data.steps[s.step])]))} />
      {run?.state === "parked" && <ParkedBand run={run} descs={data.steps} steps={planSteps} isBusy={actions.isBusy} onGoOn={() => actions.goOn(run)} onFinish={() => actions.goOn(run, { again: false })} onAssets={onAssets} />}
      <div class="rc-body">
        {step && <StepForm step={planSteps.find((s) => s.id === step.id) ?? step} desc={data.steps[step.step]} knobs={knobs[step.id] || {}} disabled={!!run}
          onKnob={(name, value) => setKnobs((now) => ({ ...now, [step.id]: { ...(now[step.id] || {}), [name]: value } }))} onStop={(stop) => setStops((now) => ({ ...now, [step.id]: stop }))}
          reads={run ? null : board.failed ? null : countsOn(board.items, target.group)} unread={!run && board.failed} />}
        <Made run={run} steps={planSteps} descs={data.steps} onOpenTab={onOpenTab} onAssets={onAssets} />
      </div>
      <PlannerBand planner={planner} steps={run ? null : draft ?? recipe?.steps ?? null} descs={data.steps} />
      {saving && draft && <SaveRecipeDialog steps={withStopsOn(draft, stops)} suggested={planName()} onClose={() => setSaving(false)}
        onSaved={(saved) => { setSaving(false); setDraft(null); data.reloadRecipes(); chosen.setRecipe(saved.id); }} />}
    </>
  );
}

// What the strip says under a step: running, cut off there, where the run failed or was stopped,
// that it stops for you, or what it gives.
function stepNote(state: string, step: StripStep, desc: StepDesc | undefined): string {
  if (state === "running") return t("running");
  if (state === "interrupted") return t("cut off");
  if (state === "failed") return t("failed");
  if (state === "stopped") return t("stopped");
  if (step.stop || desc?.stops) return t("stops for you");
  return desc?.gives ? t("gives {what}", { what: argLabel(desc.gives) }) : step.step;
}

// A plan with the stops asked for on the place folded into its steps.
function withStopsOn(steps: PlanStep[], stops: Record<string, boolean>): PlanStep[] {
  return steps.map((spec) => (spec.id in stops && !spec.loop ? { ...spec, stop: stops[spec.id] } : spec));
}

// The first clip a done run kept, for "then…": a kept answer of a run whose prompts were for a clip.
function keptClipOf(run: Run | null, steps: StripStep[]): string | null {
  if (!run || run.state !== "done") return null;
  const wrote = steps.find((s) => s.step === "write_prompts");
  if (!wrote || (answerOf(run, wrote.id) as { kind?: string } | null)?.kind !== "video") return null;
  const kept = steps.find((s) => s.step === "keep");
  const ids = kept ? ((answerOf(run, kept.id) as { kept?: string[] } | null)?.kept || []) : [];
  return ids[0] ?? null;
}

// The knobs for a run: each step's changed args (a field left empty is none: the step's own value
// runs), with a stop asked for folded in as `stop`.
function withStops(knobs: Knobs, stops: Record<string, boolean>): Knobs {
  const out: Knobs = Object.fromEntries(Object.entries(knobs).map(([id, args]) => [id, Object.fromEntries(Object.entries(args).filter(([, value]) => value !== ""))]));
  for (const [id, stop] of Object.entries(stops)) out[id] = { ...(out[id] || {}), stop };
  return out;
}
