// What the recipes place reads and asks of the server: the game's recipes and steps, the runs on
// its line (shared/recipe_runs.ts: read often while one runs, slowly while none does), and the
// actions on a run (run, go on, stop), one at a time.

import { useMemo, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { useAnswer } from "../../lib/hooks.js";
import { useBanner } from "../../ui/banner.js";
import { useRecipeRuns } from "../../shared/recipe_runs.js";
import type { Knobs, PlanStep, Recipe, Run, RunTarget, StepDesc } from "./model.js";

export type Recipes = {
  recipes: Recipe[];
  steps: Record<string, StepDesc>;
  runs: Run[];
  loading: boolean;
  // Why the recipes could not be read, if they could not.
  failed: unknown;
  reloadRecipes: () => void;
  reloadRuns: () => void;
  // A run an action answered, shown at once (the line is read again after it).
  known: (run: Run) => void;
};

// A run an action answered, and the count of line reads that has to end before the line says it.
type Answered = { run: Run; until: number };

// The line with the runs answered since put in: in its place where it has one, else at its end.
function withAnswered(line: Run[], standing: Run[]): Run[] {
  if (!standing.length) return line;
  const isOnLine = (run: Run): boolean => line.some((r) => r.id === run.id);
  return [...line.map((run) => standing.find((r) => r.id === run.id) ?? run), ...standing.filter((run) => !isOnLine(run))];
}

export function useRecipes(): Recipes {
  const listed = useAnswer(() => api.recipes.list(), []);
  const line = useRecipeRuns();
  // What an action answered stands over the line until a read asked after it ends.
  const [answered, setAnswered] = useState<Answered[]>([]);
  const runs = useMemo(() => withAnswered(line.runs, answered.filter((kept) => line.reads < kept.until).map((kept) => kept.run)), [line.runs, line.reads, answered]);
  // Read when an answer lands, which may be reads after the press that asked it.
  const reads = useRef(0);
  reads.current = line.reads;
  const known = (run: Run): void => {
    setAnswered((now) => [...now.filter((kept) => kept.run.id !== run.id && reads.current < kept.until), { run, until: reads.current + 1 }]);
    line.reload();
  };
  const steps = Object.fromEntries((listed.answer?.steps || []).map((step) => [step.id, step]));
  return {
    recipes: listed.answer?.recipes || [], steps, runs, loading: listed.loading, failed: listed.error,
    reloadRecipes: listed.reload, reloadRuns: line.reload, known,
  };
}

export type RunActions = {
  // An action asked and not answered yet: the run's buttons wait for it.
  isBusy: boolean;
  run: (recipe: Recipe, on: RunTarget, knobs: Knobs) => Promise<Run | null>;
  runPlan: (name: string, steps: PlanStep[], recipe: string | null) => Promise<Run | null>;
  goOn: (run: Run, given?: Record<string, unknown>) => void;
  stop: (run: Run) => void;
  // Let the held line go on (after a restart): a run cut off goes first, from the step it was on.
  resume: () => void;
};

// The asks on a run; one at a time (a second press while one is on its way is dropped), each
// telling the person when the server says no, and showing the run it answered at once.
export function useRunActions({ known, reloadRuns }: Pick<Recipes, "known" | "reloadRuns">): RunActions {
  const showBanner = useBanner();
  const [isBusy, setBusy] = useState(false);
  const isAsking = useRef(false);
  const asked = <T>(ask: () => Promise<T>): Promise<T | null> => {
    if (isAsking.current) return Promise.resolve(null);
    isAsking.current = true;
    setBusy(true);
    return ask()
      .catch((e) => { showBanner.error(e); return null; })
      .finally(() => { isAsking.current = false; setBusy(false); });
  };
  const after = (ask: () => Promise<{ run: Run }>): Promise<Run | null> =>
    asked(ask).then((answer) => { if (answer) known(answer.run); return answer?.run ?? null; });
  return {
    isBusy,
    run: (recipe, on, knobs) => after(() => api.recipes.run(recipe.id, { on, knobs })),
    runPlan: (name, steps, recipe) => after(() => api.recipes.runPlan({ name, steps, recipe })),
    goOn: (run, given = {}) => { after(() => api.recipes.goOn(run.id, given)); },
    stop: (run) => { after(() => api.recipes.stop(run.id)); },
    resume: () => { asked(() => api.recipes.resume()).then(reloadRuns); },
  };
}
