// Work a session dialog waits for that is not on the render line (gaps canvas 2026-11-15, row 7):
// the writer, a vision model, a split into layers, a build. The dialog starts it here and can then
// be closed: the work goes on, the title bar's jobs pill holds a strip for it with the button that
// opens the dialog again, and a toast says once when it has ended. What it answered is given to
// `onDone`, which writes it into the session's state (dialog_sessions.ts), so the dialog opened
// again shows it. Nothing of a task is kept over a reload: the request it waited for is gone.
//
//   const task = useTask(session.id);
//   task.start(t("the writer"), () => api.story.steps.fromSentence(body), (wrote) => update({ wrote }));
//   <Dialog onClose={closeDialog}> ... disabled={task.busy} ... {task.problem}

import { errorText } from "../lib/i18n.js";
import { sessionOf, sessionsChanged, useDialogSessions } from "./dialog_sessions.js";

export type SessionTask = {
  ask: number; // which start this is: an answer to an earlier one is not heard
  label: string; // what it waits for, said in the strip: "the writer"
  running: boolean;
  problem: string;
  done: number;
  total: number | null;
  startedAt: number;
  told: boolean; // its ending was said (a toast, or the dialog was open)
  seen: boolean; // its dialog was opened since it ended, or its strip dismissed
  hidden: boolean; // its strip was hidden while it ran
  jobId: string | null; // the tracked job it waits for (state/progress.tsx): the strip counts with it
};

// What the work is handed: how far it is, and whether it was dropped (to stop between steps).
// `follow(jobId)`: the work is a tracked job, whose count and time the task's strip then shows
// (the job's own strip gives way to it).
export type TaskReport = { step: (done: number, total: number) => void; follow: (jobId: string) => void; isDropped: () => boolean };

const tasks = new Map<string, SessionTask>();
let asks = 0;

export const taskOf = (id: string): SessionTask | undefined => tasks.get(id);
export const allTasks = (): [string, SessionTask][] => [...tasks.entries()];

// A change to the task of session `id`, when it is still the one asked as `ask` (null: whichever).
function changeTask(id: string, ask: number | null, change: Partial<SessionTask>): boolean {
  const now = tasks.get(id);
  if (!now || (ask !== null && now.ask !== ask)) return false;
  if (sessionOf(id)) tasks.set(id, { ...now, ...change }); else tasks.delete(id);
  sessionsChanged();
  return !!sessionOf(id);
}

// Start `work` for session `id`; a second start while one runs is ignored. `onDone` hears the
// answer whether or not the dialog is still open.
export function startTask<Answer>(id: string, label: string, work: (report: TaskReport) => Promise<Answer>, onDone: (answer: Answer) => void): void {
  if (tasks.get(id)?.running) return;
  const ask = ++asks;
  tasks.set(id, { ask, label, running: true, problem: "", done: 0, total: null, startedAt: Date.now(), told: false, seen: false, hidden: false, jobId: null });
  sessionsChanged();
  const report: TaskReport = {
    step: (done, total) => { changeTask(id, ask, { done, total }); },
    follow: (jobId) => { changeTask(id, ask, { jobId }); },
    isDropped: () => tasks.get(id)?.ask !== ask,
  };
  new Promise<Answer>((resolve) => resolve(work(report))).then(
    (answer) => { if (changeTask(id, ask, { running: false })) onDone(answer); },
    (error) => { changeTask(id, ask, { running: false, problem: errorText(error) }); },
  );
}

// The task let go: running, its answer is no longer heard; ended, its strip and problem go.
export function dropTask(id: string): void {
  if (tasks.delete(id)) sessionsChanged();
}

export const markTask = (id: string, change: Partial<Pick<SessionTask, "told" | "seen" | "hidden">>): void => {
  changeTask(id, null, change);
};

export type TaskHandle = {
  task: SessionTask | undefined;
  busy: boolean;
  problem: string;
  start: <Answer>(label: string, work: (report: TaskReport) => Promise<Answer>, onDone: (answer: Answer) => void) => void;
  drop: () => void;
};

// The task of session `id`, drawn again as it moves.
export function useTask(id: string): TaskHandle {
  useDialogSessions();
  const task = tasks.get(id);
  return {
    task,
    busy: !!task?.running,
    problem: task?.problem || "",
    start: (label, work, onDone) => startTask(id, label, work, onDone),
    drop: () => dropTask(id),
  };
}
