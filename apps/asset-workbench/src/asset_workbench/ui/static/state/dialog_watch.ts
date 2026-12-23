// What follows the dialog sessions (dialog_sessions.ts) while no dialog is open: each render a
// session asked for is settled from the render line by its id (so a reload, or a dialog closed
// since, loses nothing), one the line no longer holds is let go, and a session whose renders have
// all ended is told once, by a toast with the button that opens its dialog. Also the strips the
// jobs page draws for them. The shell mounts it (app/session_dialogs.tsx).

import { useContext, useEffect, useRef } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import type { Toaster } from "../ui/banner.js";
import { t, tn } from "../lib/i18n.js";
import { JobContext } from "./progress_context.js";
import { ENDED, freshJob, isCutOff, renderResultOf } from "./progress_model.js";
import type { JobItem, RenderLine, TrackedJob } from "./progress_model.js";
import { allSessions, changeSession, isKeepable, isWatched, launchDialog, reopenDialog, sessionOf, setRun, useDialogSessions, wordsOf } from "./dialog_sessions.js";
import type { DialogSession, OpenedDialog, SessionRun } from "./dialog_sessions.js";
import { allTasks, cutByReload, dropRunningTasks, markTask } from "./dialog_tasks.js";
import type { SessionTask } from "./dialog_tasks.js";

const isSettled = (run: SessionRun): boolean => run.made !== null || !!run.failed;
const runsOf = (session: DialogSession): SessionRun[] => Object.values(session.runs);
// The renders this page has seen in the line: one gone from it since was taken off it, one never
// seen there ended while the page was away and was dropped from the line's list of ended ones.
const seenInLine = new Set<string>();

// A run whose entry ended, as the entry says it did; the seeds seen while it ran are kept. One
// stopped (or taken off before its turn) keeps what it had made and says it was stopped.
function settled(run: SessionRun, entry: RenderLine["entries"][number]): SessionRun {
  if (entry.state === "failed") return { ...run, failed: entry.error || t("the render failed") };
  const made = renderResultOf(entry).run_image_ids || [];
  const items = made.map((imageId, index) => ({
    ...(run.items.find((item) => item.image_id === imageId) || {}), index, status: "done", image_id: imageId,
  }));
  const isStopped = entry.state === "stopped" || !!renderResultOf(entry).stopped;
  return { ...run, items, made, ...(isStopped ? { stopped: true } : {}) };
}

// A session that lost a run from the line, and whether that was while the page was away.
type LetGo = { id: string; isAway: boolean };

// Every unsettled run looked up in the line: ended there, it is settled; gone from it and no
// longer followed (taken off the line, or dropped from it since), it is let go, which is answered.
function settleRuns(line: RenderLine, isLive: (id: string) => boolean): LetGo[] {
  const entries = new Map(line.entries.map((entry) => [entry.id, entry]));
  const letGo: LetGo[] = [];
  for (const session of allSessions()) {
    for (const [key, run] of Object.entries(session.runs)) {
      if (isSettled(run) || !run.id) continue;
      const entry = entries.get(run.id);
      if (entry) seenInLine.add(run.id);
      if (entry && ENDED.includes(entry.state)) setRun(key, settled(run, entry));
      else if (!entry && !isLive(run.id)) {
        setRun(key, null);
        letGo.push({ id: session.id, isAway: !seenInLine.has(run.id) });
      }
    }
  }
  return letGo;
}

// A launched session whose renders left the line. Ended while the page was away, that is said
// once: what they made is in assets, and nothing here can show it. Left with no render at all,
// the session is no longer followed: it has no strip, and is not kept with the project.
function tellLetGo(letGo: LetGo[], showBanner: Toaster): void {
  for (const id of new Set(letGo.map((one) => one.id))) {
    const session = sessionOf(id);
    if (!session?.launched) continue;
    const away = letGo.filter((one) => one.id === id && one.isAway).length;
    const what = wordsOf(session)?.title(session);
    if (away && what) {
      showBanner.info(tn(away, "{what}: {n} render ended while this page was away and is no longer in the line; what it made is in assets",
        "{what}: {n} renders ended while this page was away and are no longer in the line; what they made is in assets", { what }), { key: "dialog:" + id });
    }
    if (!runsOf(session).length) changeSession(id, { launched: false });
  }
}

// How a session's renders went: how many did not run, whether one was stopped, and how many
// images were made of those asked for.
export type Outcome = { failed: number; isStopped: boolean; made: number; total: number };

export function outcomeOf(session: DialogSession): Outcome {
  const runs = runsOf(session);
  return {
    failed: runs.filter((run) => run.failed).length,
    isStopped: runs.some((run) => run.stopped),
    made: runs.reduce((sum, run) => sum + (run.made?.length ?? 0), 0),
    total: runs.reduce((sum, run) => sum + run.total, 0),
  };
}

// The outcome in a few words, as the session's row says it.
export function outcomeText({ failed, isStopped, made, total }: Outcome): string {
  if (failed) return t("{n} failed", { n: failed });
  if (isStopped) return t("stopped · {made} of {total} made", { made, total });
  return made < total ? t("only {made} of {total} made", { made, total }) : t("ready");
}

// A launched session whose renders have all ended says so once, unless its dialog is open: ready
// only when everything asked for was made.
function tellDone(session: DialogSession, opened: OpenedDialog | null, showBanner: Toaster): void {
  const runs = runsOf(session);
  if (!session.launched || session.told || !runs.length || !runs.every(isSettled)) return;
  changeSession(session.id, { told: true });
  const words = wordsOf(session);
  if (!words || opened?.id === session.id || isWatched(session.id)) return;
  const { failed, isStopped, made, total } = outcomeOf(session);
  const what = words.title(session);
  const how = { key: "dialog:" + session.id, action: { label: words.reopen(session), onClick: () => reopenDialog(session.id) } };
  if (failed) showBanner.warn(t("{what}: {n} of its renders failed", { what, n: failed }), how);
  else if (isStopped) showBanner.info(t("{what}: stopped; {made} of {total} were made", { what, made, total }), how);
  else if (made < total) showBanner.warn(t("{what}: only {made} of {total} were made", { what, made, total }), how);
  else showBanner.done(t("{what}: the renders are ready", { what }), how);
}

// What a dialog calls once its renders are on the line: the dialog closes, and `text` says once,
// in a toast with the button that opens it again, that the title bar follows them from here. A
// session too long to keep with the project is followed by this page only, which the toast says.
export function useLaunch(id: string): (text: string) => void {
  const showBanner = useBanner();
  return (text) => {
    launchDialog(id);
    const session = sessionOf(id);
    const words = session && wordsOf(session);
    const said = session && !isKeepable(session) ? text + " " + t("It is too long to keep over a reload: leave this page open until it is done.") : text;
    showBanner.info(said, {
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
    tellLetGo(settleRuns(line, isLive), showBanner);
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
  if (task.problem) showBanner.warn(t("{what}: failed", { what }), how);
  else showBanner.done(t("{what}: ready", { what }), how);
}

// A session as the jobs page draws it: one strip for all its renders, the jobs it stands for,
// the one rendering now, and whether one of them was cut off by a restart (held until the line
// is resumed).
export type DialogStrip = { session: DialogSession; job: TrackedJob; current: TrackedJob | null; mine: TrackedJob[]; isCutOff: boolean };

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
  return { session, job, current, mine, isCutOff: mine.some(isCutOff) };
}

// The strips of the launched sessions, and the ids of the jobs they stand for.
export function dialogStrips(sessions: DialogSession[], jobs: TrackedJob[]): { strips: DialogStrip[]; owned: Set<string> } {
  const shown = sessions.filter((session) => session.launched && !session.dismissed && runsOf(session).length > 0);
  const owned = new Set(sessions.filter((session) => session.launched).flatMap((session) => runsOf(session).map((run) => run.id || "")));
  return { strips: shown.map((session) => stripOf(session, jobs)), owned };
}

// A session's task as the jobs page draws it: one strip, shown while it runs (hidden, it stays in
// the list and is left out of the pill's count) and, ended, until its dialog is opened or the
// strip dismissed. A task that follows a tracked job
// counts with it, and that job's own strip is left out (`owned`).
export type TaskStrip = { session: DialogSession; task: SessionTask; job: TrackedJob };

function taskStrip(session: DialogSession, task: SessionTask, followed: TrackedJob | undefined): TaskStrip {
  const title = wordsOf(session)?.title(session) || session.kind;
  const job: TrackedJob = {
    ...freshJob("task:" + session.id, title, null),
    // Its job waiting its turn on the render line (a describe, a split): the strip says its place.
    queued: !!(task.running && followed?.queued), place: followed?.place, entry: followed?.entry,
    running: task.running, done: followed?.done ?? task.done, total: followed?.total ?? task.total,
    phase: followed?.phase ?? null, elapsed_ms: followed?.elapsed_ms || Date.now() - task.startedAt,
    problem: task.problem ? t("{what}: failed", { what: title }) : null,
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
