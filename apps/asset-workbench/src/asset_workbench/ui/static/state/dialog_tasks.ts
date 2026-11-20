// Work a session dialog waits for that is not on the render line (gaps canvas 2026-11-15, row 7):
// the writer, a vision model, a split into layers, a build. The dialog starts it here and can then
// be closed: the work goes on, the title bar's jobs pill holds a strip for it with the button that
// opens the dialog again, and a toast says once when it has ended. What it answered is given to
// `onDone`, which writes it into the session's state (dialog_sessions.ts), so the dialog opened
// again shows it.
//
// A task ends told, never silently. Stopped (the strip's stop, another game opened), its request
// is aborted through `report.signal`, which the server takes as its page leaving: it stops what it
// can and keeps nothing (web/leaving.py). Nothing of a task is kept over a reload, which aborts its
// request the same way; what was running then is noted for the next load to say (`cutByReload`).
//
//   const task = useTask(session.id);
//   task.start(t("the writer"), () => api.story.steps.fromSentence(body), (wrote) => update({ wrote }));
//   <Dialog onClose={closeDialog}> ... disabled={task.busy} ... {task.problem}

import * as api from "../lib/api.js";
import { errorText } from "../lib/i18n.js";
import { sessionOf, sessionsChanged, useDialogSessions, wordsOf } from "./dialog_sessions.js";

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
// (the job's own strip gives way to it). `signal` goes with each request the work waits on.
export type TaskReport = {
  step: (done: number, total: number) => void;
  follow: (jobId: string) => void;
  isDropped: () => boolean;
  signal: AbortSignal;
};

// A running task's request: how to give it up, and when its work (and what it tidies) has ended.
type Running = { ask: number; stop: AbortController; ended: Promise<void> };

const tasks = new Map<string, SessionTask>();
const running = new Map<string, Running>();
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
  const stop = new AbortController();
  const report: TaskReport = {
    step: (done, total) => { changeTask(id, ask, { done, total }); },
    follow: (jobId) => { changeTask(id, ask, { jobId }); },
    isDropped: () => tasks.get(id)?.ask !== ask,
    signal: stop.signal,
  };
  const ended = new Promise<Answer>((resolve) => resolve(work(report))).then(
    (answer) => { if (changeTask(id, ask, { running: false })) onDone(answer); },
    (error) => { changeTask(id, ask, { running: false, problem: errorText(error) }); },
  ).finally(() => { if (running.get(id)?.ask === ask) running.delete(id); });
  running.set(id, { ask, stop, ended });
}

// The task let go: ended, its strip and problem go. Running, it is stopped: its request is
// aborted and the job it follows asked to stop, so the server works no further; its answer is no
// longer heard. Answers once its work has ended (it may tidy up after itself).
export function dropTask(id: string): Promise<void> {
  const task = tasks.get(id);
  const live = running.get(id);
  running.delete(id);
  if (tasks.delete(id)) sessionsChanged();
  if (!task?.running || !live) return Promise.resolve();
  // A job that already ended has nothing to cancel, and a task stopped is not news when it fails.
  if (task.jobId) api.cancelJob(task.jobId).catch(() => {});
  live.stop.abort();
  return live.ended.catch(() => {});
}

// What a running task is called, as its strip and its toasts say it.
const titleOf = (id: string, task: SessionTask): string => {
  const session = sessionOf(id);
  return (session && wordsOf(session)?.title(session)) || task.label;
};

// Every running task stopped (another game is opened): what each was called, and when all have ended.
export function dropRunningTasks(): { stopped: string[]; ended: Promise<unknown> } {
  const live = allTasks().filter(([, task]) => task.running);
  const stopped = live.map(([id, task]) => titleOf(id, task));
  return { stopped, ended: Promise.all(live.map(([id]) => dropTask(id))) };
}

// A reload ends every task with the page. What is running as the unload is asked for is left in
// this tab's storage, so the page that loads next can say what was cut off (`cutByReload`, read
// once). Noted then and not as the page hides: by then the browser has given the requests up and
// the tasks have ended on that. A page that stays after all is put right by the next unload,
// which notes what runs then, or nothing.
const CUT = "asset-workbench:tasks-cut-by-reload";

function noteOnLeaving(): void {
  const cut = allTasks().filter(([, task]) => task.running).map(([id, task]) => titleOf(id, task));
  try {
    if (cut.length) sessionStorage.setItem(CUT, JSON.stringify(cut)); else sessionStorage.removeItem(CUT);
  } catch (error) {
    /* storage can be blocked: the reload is then silent, as it was */
  }
}
if (typeof window !== "undefined") window.addEventListener("beforeunload", noteOnLeaving);

export function cutByReload(): string[] {
  try {
    const cut: unknown = JSON.parse(sessionStorage.getItem(CUT) || "[]");
    sessionStorage.removeItem(CUT);
    return Array.isArray(cut) ? cut.filter((what): what is string => typeof what === "string") : [];
  } catch (error) {
    return [];
  }
}

// What a task made that is of no use once a reload cuts it off (the tab opened for prompts that
// were then never written). The task notes it under its kind while it works and forgets it when
// it ends; what is still noted when the page loads next is handed to that kind's undo, in the
// game it was made in (`undoCut`). Kept in this tab's storage, like what a reload cut off.
const UNDO = "asset-workbench:tasks-to-undo";
type Undo = { kind: string; game: string | null; value: string };
const undos = new Map<string, (value: string) => Promise<unknown>>();

function notedUndos(): Undo[] {
  try {
    const noted: unknown = JSON.parse(sessionStorage.getItem(UNDO) || "[]");
    return Array.isArray(noted) ? noted as Undo[] : [];
  } catch (error) {
    return [];
  }
}

function noteUndos(noted: Undo[]): void {
  try {
    if (noted.length) sessionStorage.setItem(UNDO, JSON.stringify(noted)); else sessionStorage.removeItem(UNDO);
  } catch (error) {
    /* storage can be blocked: a reload then leaves what was made, as it did */
  }
}

export function registerUndo(kind: string, undo: (value: string) => Promise<unknown>): void {
  undos.set(kind, undo);
}

// `value` is noted for `kind`'s undo; answers how it is forgotten once the task has ended.
export function noteUndo(kind: string, value: string): () => void {
  const game = api.projects.opened();
  noteUndos([...notedUndos(), { kind, game, value }]);
  return () => noteUndos(notedUndos().filter((one) => !(one.kind === kind && one.game === game && one.value === value)));
}

// What a reload left noted is undone, once, for the game now open; answers how many were.
export async function undoCut(game: string | null): Promise<number> {
  const noted = notedUndos();
  noteUndos([]);
  const mine = noted.filter((one) => one.game === game && undos.has(one.kind));
  // Each undo is tried on its own; one that fails (its work already gone) does not stop the rest.
  await Promise.all(mine.map((one) => undos.get(one.kind)!(one.value).catch(() => {})));
  return mine.length;
}

export const markTask = (id: string, change: Partial<Pick<SessionTask, "told" | "seen" | "hidden">>): void => {
  changeTask(id, null, change);
};

export type TaskHandle = {
  task: SessionTask | undefined;
  busy: boolean;
  problem: string;
  start: <Answer>(label: string, work: (report: TaskReport) => Promise<Answer>, onDone: (answer: Answer) => void) => void;
  drop: () => Promise<void>;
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
