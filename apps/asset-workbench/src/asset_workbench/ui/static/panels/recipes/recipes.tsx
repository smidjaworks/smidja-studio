// The recipes place (recipes canvas, V2, picked 2026-11-08): a recipe's steps as a strip across
// the top (the shared Stepper), the chosen step's form below with what the run made so far
// beside it, and the run's buttons in the head. A recipe is a named plan of steps run on the
// server; a run is the plan on a board or one of its groups, which parks where a step needs you
// (docs/spec/sections/recipes.md). The planner band at the foot writes a plan from a line; it
// shows as the place's draft, to run, change by hand or save as a recipe.

import type { JSX } from "preact";
import { useEffect, useMemo, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { Loading } from "../../ui/empty.js";
import { Stepper } from "../stepper.js";
import { t } from "../../lib/i18n.js";
import { RecipesHead } from "./head.js";
import type { Group, RunTarget } from "./head.js";
import { Made, ParkedBand } from "./made.js";
import { PlannerBand } from "./planner.js";
import { SaveRecipeDialog } from "./save_dialog.js";
import { StepForm } from "./step_form.js";
import { answerOf, isLive, runsOf, stepLabel, stepState, stripSteps } from "./model.js";
import type { PlanStep, Recipe, Run, StripStep } from "./model.js";
import { useRecipes, useRunActions } from "./use_recipes.js";

type Knobs = Record<string, Record<string, unknown>>;

type RecipesPlaceProps = { onOpenTab: (id: string) => void; onAssets: () => void };

// The groups of the active board, for the run's target.
function useGroups(): Group[] {
  const [groups, setGroups] = useState<Group[]>([]);
  useEffect(() => {
    api.board.boards()
      .then((list) => api.board.read(list.active))
      .then((board) => setGroups((board.items as { id: string; kind: string; name?: string }[]).filter((it) => it.kind === "group").map((it) => ({ id: it.id, name: it.name || t("a group") }))))
      .catch(() => setGroups([]));
  }, []);
  return groups;
}

// Which recipe, run and step the place is on; the step follows the run's progress while it runs.
// A draft (the planner's plan) stands in for the recipe's steps until it is run or dropped.
function useChosen(recipes: Recipe[], runs: Run[], draft: PlanStep[] | null) {
  const [recipeId, setRecipeId] = useState<string | null>(null);
  const [runId, setRunId] = useState<string | null>(null);
  const [stepId, setStepId] = useState<string | null>(null);
  const recipe = recipes.find((r) => r.id === recipeId) ?? recipes[0] ?? null;
  const ofRecipe = runsOf(runs, recipe?.id ?? null);
  const run = ofRecipe.find((r) => r.id === runId) ?? null;
  const steps = useMemo(() => stripSteps((run ? (run.body as { steps: Recipe["steps"] }).steps : draft || recipe?.steps) || []), [run, recipe, draft]);
  const states = steps.map((step) => stepState(run, step, steps));
  const followed = steps[states.findIndex((state) => state === "running" || state === "parked")] ?? null;
  const step = steps.find((s) => s.id === stepId) ?? followed ?? steps[0] ?? null;
  return { recipe, run, ofRecipe, steps, states, step, setRecipe: (id: string) => { setRecipeId(id); setRunId(null); setStepId(null); }, setRun: (id: string | null) => { setRunId(id); setStepId(null); }, setStep: setStepId };
}

export function RecipesPlace({ onOpenTab, onAssets }: RecipesPlaceProps): JSX.Element {
  const data = useRecipes();
  const actions = useRunActions(data.reloadRuns);
  const [draft, setDraft] = useState<PlanStep[] | null>(null);
  const [saving, setSaving] = useState(false);
  const chosen = useChosen(data.recipes, data.runs, draft);
  const groups = useGroups();
  const [target, setTarget] = useState<RunTarget>({ board: null, group: null });
  const [knobs, setKnobs] = useState<Knobs>({});
  const [stops, setStops] = useState<Record<string, boolean>>({});
  if (data.loading && data.recipes.length === 0) return <Loading>{t("reading the recipes…")}</Loading>;
  const { recipe, run, steps, states, step } = chosen;
  const planSteps: StripStep[] = steps.map((s) => ({ ...s, stop: stops[s.id] ?? s.stop }));
  const start = () => { if (recipe) actions.run(recipe, target, withStops(knobs, stops)).then((made) => { if (made) chosen.setRun(made.id); }); };
  const planName = () => (recipe ? `${recipe.name} · ${t("planned")}` : t("a plan"));
  const runPlan = () => { if (draft) actions.runPlan(planName(), withStopsOn(draft, stops), recipe?.id ?? null).then((made) => { if (made) { setDraft(null); chosen.setRun(made.id); } }); };
  const planned = (steps: PlanStep[]) => { setDraft(steps); setStops({}); setKnobs({}); chosen.setRun(null); };
  const keptClip = keptClipOf(run, steps);
  const then = keptClip ? data.recipes.filter((r) => r.takes === "clip") : [];
  const onThen = (next: Recipe) => { if (keptClip) actions.run(next, { board: null, group: null, render: keptClip }, {}).then((made) => { if (made) { chosen.setRecipe(next.id); chosen.setRun(made.id); } }); };
  return (
    <div class="rc-place">
      <RecipesHead recipes={data.recipes} recipe={recipe} runs={chosen.ofRecipe} run={run} groups={groups} target={target}
        onRecipe={(id) => { setDraft(null); chosen.setRecipe(id); }} onRun={chosen.setRun} onTarget={setTarget} onStart={start} onStop={() => run && actions.stop(run)}
        draft={!!draft && !run} onRunPlan={runPlan} onSave={() => setSaving(true)} then={then} onThen={onThen} />
      <Stepper half="make" place="recipes" steps={planSteps.map((s) => ({ id: s.id, name: stepLabel(data.steps[s.step], s.step) }))} active={step?.id ?? ""}
        done={new Set(planSteps.filter((_, i) => states[i] === "done").map((s) => s.id))} disabled={new Set()} onStep={chosen.setStep}
        attention={new Set(planSteps.filter((_, i) => states[i] === "parked").map((s) => s.id))}
        notes={Object.fromEntries(planSteps.map((s, i) => [s.id, states[i] === "running" ? t("running") : s.stop || data.steps[s.step]?.stops ? t("stops for you") : s.step]))} />
      {run?.state === "parked" && <ParkedBand run={run} descs={data.steps} steps={planSteps} onGoOn={() => actions.goOn(run)} onAssets={onAssets} />}
      <div class="rc-body">
        {step && <StepForm step={planSteps.find((s) => s.id === step.id) ?? step} desc={data.steps[step.step]} knobs={knobs[step.id] || {}} disabled={!!run && (isLive(run) || run.state === "parked")}
          onKnob={(name, value) => setKnobs({ ...knobs, [step.id]: { ...(knobs[step.id] || {}), [name]: value } })} onStop={(stop) => setStops({ ...stops, [step.id]: stop })} />}
        <Made run={run} steps={planSteps} descs={data.steps} onOpenTab={onOpenTab} onAssets={onAssets} />
      </div>
      <PlannerBand on={target} steps={run ? null : draft} descs={data.steps} onPlanned={planned} />
      {saving && draft && <SaveRecipeDialog steps={withStopsOn(draft, stops)} suggested={planName()} onClose={() => setSaving(false)}
        onSaved={(saved) => { setSaving(false); setDraft(null); data.reloadRecipes(); chosen.setRecipe(saved.id); }} />}
    </div>
  );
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

// The knobs for a run: each step's changed args, with a stop asked for folded in as `stop`.
function withStops(knobs: Knobs, stops: Record<string, boolean>): Knobs {
  const out: Knobs = { ...knobs };
  for (const [id, stop] of Object.entries(stops)) out[id] = { ...(out[id] || {}), stop };
  return out;
}
