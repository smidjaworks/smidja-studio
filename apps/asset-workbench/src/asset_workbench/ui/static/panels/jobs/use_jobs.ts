// The jobs bar's rows, read from where each kind of work is held: the tracked jobs and the render
// line (state/progress.tsx), the dialogs' renders and tasks (state/dialog_sessions.ts,
// dialog_tasks.ts), the work the page does itself (state/page_work.ts), and the recipes line
// (recipe_line.ts: read every few seconds while a game is open).
// The shell holds them (app/shell.ts): the title bar's pill counts them and the bar lists them.

import { useContext } from "../../vendor/hooks.module.js";
import { useBanner } from "../../ui/banner.js";
import { useDialogSessions } from "../../state/dialog_sessions.js";
import { dialogStrips, taskStrips } from "../../state/dialog_watch.js";
import { usePageWork } from "../../state/page_work.js";
import { JobContext } from "../../state/progress_context.js";
import type { PillCounts } from "../../state/jobs_pill.js";
import { dialogRows, taskRows } from "./dialog_rows.js";
import { heldRows, recipeRows } from "./line_rows.js";
import { useRecipeLine } from "./recipe_line.js";
import type { RunAsks } from "./line_rows.js";
import { countsOf, trackedRows, workRows } from "./rows.js";
import type { JobRow, Leave } from "./rows.js";

// `isOn`: a game is open. `isRecipesOn`: the recipes place is on, so a run has a row that opens it
// there (off, only the line held after a restart is said: a refine loop waits on it too). `leave`:
// what a button that goes to a place does first. `onOpenRun`: a run opened in the recipes place.
type JobRowsOptions = { isOn: boolean; isRecipesOn: boolean; leave: Leave; onOpenRun: (id: string) => void };

export type Jobs = { rows: JobRow[]; counts: PillCounts };

export function useJobRows({ isOn, isRecipesOn, leave, onOpenRun }: JobRowsOptions): Jobs {
  const state = useContext(JobContext);
  const { sessions, opened } = useDialogSessions();
  const works = usePageWork();
  const recipes = useRecipeLine();
  const showBanner = useBanner();
  if (!isOn) return { rows: [], counts: countsOf([]) };
  const dialogs = dialogStrips(sessions, state.jobs);
  const tasks = taskStrips(opened, state.jobs);
  const asks: RunAsks = {
    open: (id) => { leave(); onOpenRun(id); },
    ask: (what) => { what().then(recipes.reload, (error) => showBanner.error(error)); },
  };
  const rows = [
    ...trackedRows(state, new Set([...dialogs.owned, ...tasks.owned]), leave),
    ...dialogRows(dialogs.strips, state, leave),
    ...taskRows(tasks.strips, showBanner, leave),
    ...workRows(works),
    ...(isRecipesOn ? recipeRows(recipes.runs, recipes.hold, asks) : []),
    ...heldRows(state, recipes, asks),
  ];
  return { rows, counts: countsOf(rows) };
}
