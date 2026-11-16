// What follows the dialog sessions (dialog_sessions.ts) while no dialog is open: each render a
// session asked for is settled from the render line by its id (so a reload, or a dialog closed
// since, loses nothing), one the line no longer holds is let go, and a session whose renders have
// all ended is told once, by a toast with the button that opens its dialog. Also the strips the
// jobs bar draws for them. The shell mounts it (app/session_dialogs.tsx).

import { useContext, useEffect, useRef } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import type { Toaster } from "../ui/banner.js";
import { t } from "../lib/i18n.js";
import { JobContext } from "./progress_context.js";
import { ENDED, freshJob } from "./progress_model.js";
import type { JobItem, RenderLine, TrackedJob } from "./progress_model.js";
import { allSessions, changeSession, launchDialog, reopenDialog, sessionOf, setRun, useDialogSessions, wordsOf } from "./dialog_sessions.js";
import type { DialogSession, OpenedDialog, SessionRun } from "./dialog_sessions.js";
import { allTasks, cutByReload, dropRunningTasks, markTask } from "./dialog_tasks.js";
import type { SessionTask } from "./dialog_tasks.js";

const isSettled = (run: SessionRun): boolean => run.made !== null || !!run.failed;
const runsOf = (session: DialogSession): SessionRun[] => Object.values(session.runs);

// A run whose entry ended, as the entry says it did; the seeds seen while it ran are kept.
function settled(run: SessionRun, entry: RenderLine["entries"][number]): SessionRun {
  if (entry.state === "failed") return { ...run, failed: entry.error || t("the render failed") };
  const made = entry.result?.run_image_ids || [];
  const items = made.map((imageId, index) => ({
    ...(run.items.find((item) => item.image_id === imageId) || {}), index, status: "done", image_id: imageId,
  }));
  return { ...run, items, made };
}

// Every unsettled run looked up in the line: ended there, it is settled; gone from it and no
// longer followed (taken off the line, or dropped from it since), it is let go.
function settleRuns(line: RenderLine, isLive: (id: string) => boolean): void {
  const entries = new Map(line.entries.map((entry) => [entry.id, entry]));
  for (const session of allSessions()) {
    for (const [key, run] of Object.entries(session.runs)) {
      if (isSettled(run) || !run.id) continue;
      const entry = entries.get(run.id);
      if (entry && ENDED.includes(entry.state)) setRun(key, settled(run, entry));
      else if (!entry && !isLive(run.id)) setRun(key, null);
    }
  }
}

// A launched session whose renders have all ended says so once, unless its dialog is open.
function tellDone(session: DialogSession, opened: OpenedDialog | null, showBanner: Toaster): void {
  const runs = runsOf(session);
  if (!session.launched || session.told || !runs.length || !runs.every(isSettled)) return;
  changeSession(session.id, { told: true });
  const words = wordsOf(session);
  if (!words || opened?.id === session.id) return;
  const failed = runs.filter((run) => run.failed).length;
  const what = words.title(session);
  const how = { key: "dialog:" + session.id, action: { label: words.reopen(session), onClick: () => reopenDialog(session.id) } };
  if (failed) showBanner.warn(t("{what}: {n} of its renders did not run", { what, n: failed }), how);
  else showBanner.done(t("{what}: the renders are ready", { what }), how);
}

// What a dialog calls once its renders are on the line: the dialog closes, and `text` says once,
// in a toast with the button that opens it again, that the title bar follows them from here.
export function useLaunch(id: string): (text: string) => void {
  const showBanner = useBanner();
  return (text) => {
    launchDialog(id);
    const session = sessionOf(id);
    const words = session && wordsOf(session);
    showBanner.info(text, {
      key: "dialog:" + id,
      action: session && words ? { label: words.reopen(session), onClick: () => reopenDialog(id) } : null,
    });
  };
}

// `isReady`: the open project's preferences are the ones the sessions were read from.
export function useDialogWatch(isReady: boolean): void {
  const { line, isLive } = useContext(JobContext);
  const { opened } = useDialogSessions();
  const showBanner = useBanner();
  useEffect(() => {
    if (!isReady || !line) return;
    settleRuns(line, isLive);
    for (const session of allSessions()) tellDone(session, opened, showBanner);
  });
  useEffect(() => {
    for (const [id, task] of allTasks()) tellTask(id, task, opened, showBanner);
  });
}

// The tasks still running when another game is opened are stopped, each said once; answers when
// their work has ended. The sessions are the game's, so nothing of them could be shown in the next.
function stopForGame(showBanner: Toaster): Promise<unknown> {
  const { stopped, ended } = dropRunningTasks();
  for (const what of stopped) showBanner.warn(t("{what}: stopped, another game was opened", { what }));
  return ended;
}

// How a task ends when it is not by its answer: stopped before the server opens another game
// (and, should a game be found open that this page did not ask for, as its sessions are read:
// the function answered), or cut off by a reload, which the page loaded next says.
export function useTaskEndings(): () => void {
  const showBanner = useBanner();
  const banner = useRef(showBanner);
  banner.current = showBanner;
  useEffect(() => {
    for (const what of cutByReload()) banner.current.warn(t("{what}: cut off by a reload; ask again", { what }));
    // Opening the game that is open changes nothing: its tasks go on.
    return api.beforeProjectChange(async (id) => { if (id !== api.projects.opened()) await stopForGame(banner.current); });
  }, []);
  return () => { stopForGame(banner.current); };
}

// A task that has ended says so once: by a toast with the button that opens its dialog, or, its
// dialog being open, by the dialog itself (which then has been seen).
function tellTask(id: string, task: SessionTask, opened: OpenedDialog | null, showBanner: Toaster): void {
  if (task.running || task.told) return;
  const session = sessionOf(id);
  const words = session && wordsOf(session);
  if (opened?.id === id || !session || !words) return markTask(id, { told: true, seen: true });
  markTask(id, { told: true });
  const what = words.title(session);
  const how = { key: "dialog:" + id, action: { label: words.reopen(session), onClick: () => reopenDialog(id) } };
  if (task.problem) showBanner.warn(t("{what}: it did not work", { what }), how);
  else showBanner.done(t("{what}: ready", { what }), how);
}

// A session as the jobs bar draws it: one strip for all its renders, the jobs it stands for,
// and the one rendering now.
export type DialogStrip = { session: DialogSession; job: TrackedJob; current: TrackedJob | null; mine: TrackedJob[] };

function stripOf(session: DialogSession, jobs: TrackedJob[]): DialogStrip {
  const runs = runsOf(session);
  const ids = new Set(runs.map((run) => run.id));
  const mine = jobs.filter((job) => ids.has(job.id));
  const current = mine.find((job) => job.running && !job.queued) || null;
  const doneOf = (run: SessionRun) => run.made?.length ?? mine.find((job) => job.id === run.id)?.done ?? 0;
  const isRunning = runs.some((run) => !isSettled(run));
  // One item keeps the strip to a plain count: the time left is not this strip's to guess.
  const items = [{ status: isRunning ? "running" : "done" }] as unknown as JobItem[];
  const job: TrackedJob = {
    ...freshJob("dialog:" + session.id, wordsOf(session)?.title(session) || session.kind, null),
    running: isRunning, queued: isRunning && !current, items, paused: !!current?.paused, cancelling: !!current?.cancelling,
    done: runs.reduce((sum, run) => sum + doneOf(run), 0), total: runs.reduce((sum, run) => sum + run.total, 0),
    elapsed_ms: current?.elapsed_ms ?? 0, render: true,
  };
  return { session, job, current, mine };
}

// The strips of the launched sessions, and the ids of the jobs they stand for.
export function dialogStrips(sessions: DialogSession[], jobs: TrackedJob[]): { strips: DialogStrip[]; owned: Set<string> } {
  const shown = sessions.filter((session) => session.launched && !session.dismissed && runsOf(session).length > 0);
  const owned = new Set(sessions.filter((session) => session.launched).flatMap((session) => runsOf(session).map((run) => run.id || "")));
  return { strips: shown.map((session) => stripOf(session, jobs)), owned };
}

// A session's task as the jobs bar draws it: one strip, shown while it runs (hidden, it stays in
// the bar and is left out of the pill's count) and, ended, until its dialog is opened or the
// strip dismissed. A task that follows a tracked job
// counts with it, and that job's own strip is left out (`owned`).
export type TaskStrip = { session: DialogSession; task: SessionTask; job: TrackedJob };

function taskStrip(session: DialogSession, task: SessionTask, followed: TrackedJob | undefined): TaskStrip {
  const title = wordsOf(session)?.title(session) || session.kind;
  const job: TrackedJob = {
    ...freshJob("task:" + session.id, title, null),
    running: task.running, done: followed?.done ?? task.done, total: followed?.total ?? task.total,
    phase: followed?.phase ?? null, elapsed_ms: followed?.elapsed_ms || Date.now() - task.startedAt,
    problem: task.problem ? t("{what}: it did not work", { what: title }) : null,
  };
  return { session, task, job };
}

export function taskStrips(opened: OpenedDialog | null, jobs: TrackedJob[]): { strips: TaskStrip[]; owned: Set<string> } {
  const strips: TaskStrip[] = [];
  const owned = new Set<string>();
  for (const [id, task] of allTasks()) {
    const session = sessionOf(id);
    if (!session) continue;
    if (task.jobId && task.running) owned.add(task.jobId);
    if (task.seen || (!task.running && opened?.id === id)) continue;
    strips.push(taskStrip(session, task, jobs.find((job) => job.id === task.jobId)));
  }
  return { strips, owned };
}
