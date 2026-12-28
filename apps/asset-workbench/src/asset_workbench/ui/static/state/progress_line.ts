// Following the open project's render line (GET /renders) for the progress provider: read fast
// while anything in it moves and slowly otherwise, each answer turned into the jobs the page
// follows, and each render that ended settled with what it made. A switch of project leaves the
// last one's renders running on the server and follows the new one's.

import { useCallback, useEffect } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { t } from "../lib/i18n.js";
import { ENDED, answerOf, cancelled, jobsAfterLine, toAdopt, whyFailed } from "./progress_model.js";
import type { RenderEntry, RenderLine, TrackedJob } from "./progress_model.js";
import type { JobStore, LineStore } from "./progress_store.js";

// The render line is read this often while anything in it is running or waiting, and
// slowly otherwise, to notice a render asked for elsewhere (another tab, a refine loop).
const LINE_BUSY_MS = 400;
const LINE_IDLE_MS = 3000;
export const STALL_AFTER = 8; // consecutive failed polls: two seconds of a job's own poll, longer on the line's

const FAILED_WORDS: Record<string, (why: string) => string> = {
  cast: (why) => t("Making voices failed: {why}", { why }),
  record: (why) => t("Recording failed: {why}", { why }),
  effect: (why) => t("Making sounds failed: {why}", { why }),
};
const failedText = (entry: RenderEntry, why: string): string => FAILED_WORDS[entry.kind]?.(why) ?? t("Render failed: {why}", { why });

// A render's entry ended: its job finishes, and what `track` answered is settled.
function settleRender(store: JobStore, lineStore: LineStore, job: TrackedJob, entry: RenderEntry): void {
  const wait = lineStore.takePending(job.id);
  lineStore.ended.current.add(job.id);
  if (entry.state === "failed") {
    const why = whyFailed(entry);
    const error = new Error(why);
    store.finish(job.id, job.stage, failedText(entry, why));
    if (wait) wait.reject(error);
    return;
  }
  if (entry.state === "stopped" && !entry.started_at) {
    store.forget(job.id);
    if (wait) wait.reject(cancelled("taken off the line"));
    return;
  }
  const answer = answerOf(entry);
  const problem = wait && wait.outcome ? wait.outcome(answer) : null;
  store.finish(job.id, job.stage, problem);
  if (wait) wait.resolve(answer);
}

// Ended, or gone from the line (taken off it), since the last look; a render whose turn came hears so.
function settleLine(store: JobStore, lineStore: LineStore, line: RenderLine, key: string | null): void {
  const entries = new Map(line.entries.map((entry) => [entry.id, entry]));
  for (const job of store.latest.current) {
    if (!job.render || job.project !== key || !job.running) continue;
    const entry = entries.get(job.id);
    const wait = lineStore.pending.current.get(job.id);
    if (entry && entry.state === "running" && wait && !wait.started) {
      wait.started = true;
      if (wait.onStart) wait.onStart();
    }
    if (entry && ENDED.includes(entry.state)) settleRender(store, lineStore, job, entry);
    else if (!entry && !job.asking) {
      lineStore.ended.current.add(job.id);
      store.forget(job.id);
      lineStore.pending.current.delete(job.id);
      if (wait) wait.reject(cancelled("taken off the line"));
    }
  }
}

// How the line's answer for project `key` is taken in (dropped when another project opened since).
export function lineApplier(store: JobStore, lineStore: LineStore) {
  return (line: RenderLine, key: string | null): void => {
    if (key !== lineStore.project.current) return; // an answer for the project before a switch
    lineStore.lineRef.current = line;
    lineStore.setLine(line);
    // A render this page did not ask for (another tab, a refine loop, before a reload) is
    // followed like its own; one the page already follows (a refine step) is left to it.
    const adopted = toAdopt(line, (id) => store.live.current.has(id) || lineStore.ended.current.has(id));
    for (const entry of adopted) store.live.current.add(entry.id);
    store.setJobs((all) => jobsAfterLine(all, line, key, adopted));
    settleLine(store, lineStore, line, key);
  };
}

export type ApplyLine = ReturnType<typeof lineApplier>;

// Read the line, fast while anything in it is moving.
export function useLineLook(store: JobStore, lineStore: LineStore, applyLine: ApplyLine): void {
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    let misses = 0;
    let isStopped = false;
    // A look started while another was out (a control woke it) can answer first; only the
    // newest answer is applied, so an older one never turns the line back.
    let asked = 0;
    let applied = 0;
    const isBusy = () => lineStore.pending.current.size > 0
      || !!(lineStore.lineRef.current && lineStore.lineRef.current.entries.some((entry) => entry.state === "waiting" || entry.state === "running"));
    const look = () => {
      clearTimeout(timer);
      const key = lineStore.project.current;
      if (key == null) { timer = setTimeout(look, LINE_IDLE_MS); return; }
      const lookNumber = ++asked;
      api.renders.line()
        .then((line) => {
          misses = 0;
          if (lookNumber < applied) return;
          applied = lookNumber;
          applyLine(line, key);
        })
        .catch(() => {
          if (++misses >= STALL_AFTER) {
            store.setJobs((all) => all.map((job) => (job.render && job.running && !job.stalled ? { ...job, stalled: true } : job)));
          }
        })
        .finally(() => {
          // Only the newest look schedules the next, so a wake never starts a second loop.
          if (isStopped || lookNumber !== asked) return;
          timer = setTimeout(look, isBusy() ? LINE_BUSY_MS : LINE_IDLE_MS);
        });
    };
    lineStore.wakeLine.current = look;
    look();
    return () => { isStopped = true; clearTimeout(timer); };
  }, []);
}

// The app says which project is open: the line is that project's.
export function useSetProject(store: JobStore, lineStore: LineStore) {
  return useCallback((key: string | null) => {
    if (lineStore.project.current === key) return;
    const before = lineStore.project.current;
    lineStore.project.current = key;
    lineStore.lineRef.current = null;
    lineStore.setLine(null);
    // The renders of the project left behind go on in its line on the server; the page stops
    // following them here and finds them again when that project is opened.
    for (const job of store.latest.current) {
      if (job.render && job.project === before && job.running) {
        const wait = lineStore.takePending(job.id);
        store.forget(job.id);
        if (wait) wait.reject(cancelled("left running in its own project"));
      }
    }
    lineStore.wakeLine.current();
  }, []);
}
