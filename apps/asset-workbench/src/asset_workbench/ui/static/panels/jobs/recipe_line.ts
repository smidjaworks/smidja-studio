// The recipes line as the jobs bar reads it (shared/recipe_runs.ts): every few seconds while a
// game is open. The reading is a part of its own (`RecipeLineWatch`, drawn by the shell and
// drawing nothing), and what it read is handed on only when it changed, so the shell that counts
// the rows is not drawn again by every read of a line that stands still.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { useRecipeRuns } from "../../shared/recipe_runs.js";
import type { RecipeRuns } from "../../shared/recipe_runs.js";

// The bar only has to see a run start, park and end; the recipes place reads its line faster.
// The same pace with no run going, so one just started is counted soon.
const READ_MS = 2500;

export type RecipeLine = Pick<RecipeRuns, "runs" | "hold" | "reload">;

let line: RecipeLine = { runs: [], hold: { paused: false, reason: null }, reload: () => {} };
let said = "";
const listeners = new Set<() => void>();

// `isOn`: a game is open (the line is the game's, and is not read without one).
export function RecipeLineWatch({ isOn }: { isOn: boolean }): null {
  const read = useRecipeRuns({ isOn, liveMs: READ_MS, idleMs: READ_MS });
  useEffect(() => {
    const runs = isOn ? read.runs : [];
    const now = JSON.stringify([runs, read.hold]);
    line = { runs, hold: read.hold, reload: read.reload };
    if (now === said) return;
    said = now;
    for (const hear of listeners) hear();
  });
  return null;
}

// The line as last read, drawn again when it changes.
export function useRecipeLine(): RecipeLine {
  const [, bump] = useState(0);
  useEffect(() => {
    const hear = (): void => bump((count: number) => count + 1);
    listeners.add(hear);
    return () => { listeners.delete(hear); };
  }, []);
  return line;
}
