// The jobs bar's rows, read from where each kind of work is held: the tracked jobs and the render
// line (state/progress.tsx), the dialogs' renders and tasks (state/dialog_sessions.ts,
// dialog_tasks.ts), the work the page does itself (state/page_work.ts), and the recipes line
// (recipe_line.ts: read every few seconds while a game is open).
// The shell holds them (app/shell.ts): the title bar's pill counts them and the bar lists them.

import { useContext } from "../../vendor/hooks.module.js";
import { useBanner } from "../../ui/banner.js";
import { useDialogSessions } from "../../state/dialog_sessions.js";
import type { DialogSession } from "../../state/dialog_sessions.js";
import { dialogStrips, taskStrips } from "../../state/dialog_watch.js";
import { usePageWork } from "../../state/page_work.js";
import { JobContext } from "../../state/progress_context.js";
import type { JobState } from "../../state/progress_context.js";
import type { PillCounts } from "../../state/jobs_pill.js";
import { useWaiting } from "../../shared/run_review.js";
import { dialogRows, jobsOf, taskRows } from "./dialog_rows.js";
import { heldRows, recipeRows } from "./line_rows.js";
import { useRecipeLine } from "./recipe_line.js";
import type { RunAsks } from "./line_rows.js";
import { countsOf, trackedRows, workRows } from "./rows.js";
import type { JobRow, Leave, RunReview } from "./rows.js";

// `isOn`: a game is open. `isRecipesOn`: the recipes place is on, so a run's row opens it there
// (off, a run still on the line is listed all the same, with stop and nothing to open). `leave`:
// what a button that goes to a place does first. `onOpenRun`: a run opened in the recipes place.
// `onReview`: the review of what render jobs made; `reviewTick` changes whenever the assets
// change, so a finished render's count is read again when a review changes it.
type JobRowsOptions = {
  isOn: boolean; isRecipesOn: boolean; leave: Leave; onOpenRun: (id: string) => void;
  onReview: (jobs: string[]) => void; reviewTick: number;
};

export type Jobs = { rows: JobRow[]; counts: PillCounts };

// The finished render jobs, each a run whose renders can be reviewed: the tracked ones and the
// dialogs' sessions whose renders have all ended. Each is counted as it ends, and again when
// what waits in all changes.
const isSettled = (session: DialogSession): boolean =>
  session.launched && Object.values(session.runs).every((run) => run.made !== null || !!run.failed);

function useRunReview(state: JobState, sessions: DialogSession[], { onReview, reviewTick }: JobRowsOptions): RunReview {
  const ended = state.jobs.filter((job) => job.render && !job.running).map((job) => [job.id]);
  const runs = [...ended, ...sessions.filter(isSettled).map(jobsOf)];
  return { waiting: useWaiting(runs, reviewTick), open: onReview };
}

export function useJobRows(options: JobRowsOptions): Jobs {
  const { isOn, isRecipesOn, leave, onOpenRun } = options;
  const state = useContext(JobContext);
  const { sessions, opened } = useDialogSessions();
  const works = usePageWork();
  const recipes = useRecipeLine();
  const showBanner = useBanner();
  const review = useRunReview(state, sessions, options);
  if (!isOn) return { rows: [], counts: countsOf([]) };
  const dialogs = dialogStrips(sessions, state.jobs);
  const tasks = taskStrips(opened, state.jobs);
  const asks: RunAsks = {
    open: isRecipesOn ? (id) => { leave(); onOpenRun(id); } : null,
    ask: (what) => { what().then(recipes.reload, (error) => showBanner.error(error)); },
  };
  const rows = [
    ...trackedRows(state, new Set([...dialogs.owned, ...tasks.owned]), leave, review),
    ...dialogRows(dialogs.strips, state, leave, review),
    ...taskRows(tasks.strips, showBanner, leave),
    ...workRows(works),
    ...recipeRows(recipes.runs, recipes.hold, asks),
    ...heldRows(state, recipes, asks),
  ];
  return { rows, counts: countsOf(rows) };
}
