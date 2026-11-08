// What the recipes place reads and asks of the server: the game's recipes and steps, the runs on
// its line (read again while one runs), and the actions on a run (run, go on, stop).

import { useEffect, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { useAnswer } from "../../lib/hooks.js";
import { useBanner } from "../../ui/banner.js";
import { isLive } from "./model.js";
import type { PlanStep, Recipe, Run, StepDesc } from "./model.js";

const POLL_MS = 700;

export type Recipes = {
  recipes: Recipe[];
  steps: Record<string, StepDesc>;
  runs: Run[];
  loading: boolean;
  reloadRecipes: () => void;
  reloadRuns: () => void;
};

export function useRecipes(): Recipes {
  const listed = useAnswer(() => api.recipes.list(), []);
  const [runs, setRuns] = useState<Run[]>([]);
  const [tick, setTick] = useState(0);
  const reloadRuns = () => setTick((n) => n + 1);
  useEffect(() => {
    let live = true;
    api.recipes.runs().then((line) => { if (live) setRuns(line.entries); }).catch(() => {});
    return () => { live = false; };
  }, [tick]);
  // While a run is on the line, the line is read again until it has nothing running.
  const busy = runs.some((run) => isLive(run));
  useEffect(() => {
    if (!busy) return;
    const timer = setInterval(reloadRuns, POLL_MS);
    return () => clearInterval(timer);
  }, [busy]);
  const steps = Object.fromEntries((listed.answer?.steps || []).map((step) => [step.id, step]));
  return { recipes: listed.answer?.recipes || [], steps, runs, loading: listed.loading, reloadRecipes: listed.reload, reloadRuns };
}

export type RunActions = {
  run: (recipe: Recipe, on: { board?: string | null; group?: string | null; render?: string | null }, knobs: Record<string, Record<string, unknown>>) => Promise<Run | null>;
  runPlan: (name: string, steps: PlanStep[], recipe: string | null) => Promise<Run | null>;
  goOn: (run: Run, given?: Record<string, unknown>) => void;
  stop: (run: Run) => void;
};

// The asks on a run; each tells the person when the server says no, and reads the line again.
export function useRunActions(reloadRuns: () => void): RunActions {
  const showBanner = useBanner();
  const after = <T>(ask: Promise<T>): Promise<T | null> =>
    ask.then((answer) => { reloadRuns(); return answer; }).catch((e) => { showBanner.error(e); return null; });
  return {
    run: (recipe, on, knobs) => after(api.recipes.run(recipe.id, { on, knobs })).then((answer) => answer?.run ?? null),
    runPlan: (name, steps, recipe) => after(api.recipes.runPlan({ name, steps, recipe })).then((answer) => answer?.run ?? null),
    goOn: (run, given = {}) => { after(api.recipes.goOn(run.id, given)); },
    stop: (run) => { after(api.recipes.stop(run.id)); },
  };
}
