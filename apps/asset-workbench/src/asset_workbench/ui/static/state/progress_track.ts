// `track`, as the progress provider hands it out: a request run here with its progress polled
// (GET /progress/{id}) until it settles, or a render put on the project's line, whose job the
// line's reader (progress_line.ts) settles when its entry ends.

import { useCallback } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { t } from "../lib/i18n.js";
import { freshJob, isInLine, newId } from "./progress_model.js";
import type { RenderResult } from "./progress_model.js";
import { STALL_AFTER } from "./progress_line.js";
import type { JobStore, LineStore } from "./progress_store.js";
import type { RenderTrackOptions, Track, TrackOptions } from "./progress_context.js";

const POLL_MS = 250;
// A request that has had no answer to its polls for this long (two minutes) is given up on, so
// one hung request cannot hold its job for ever; stopping a stalled job does it sooner.
const GIVE_UP_AFTER = (2 * 60 * 1000) / POLL_MS;

// id of a running job -> how to stop waiting for its request.
export type GivingUp = { current: Map<string, () => void> };

// A render goes into the project's line: its job waits there until the line says it ended.
function trackRender(store: JobStore, lineStore: LineStore, label: string, opts: RenderTrackOptions<RenderResult>): Promise<unknown> {
  const id = opts.id || newId();
  const key = lineStore.project.current;
  store.live.current.add(id);
  if (opts.onId) opts.onId(id);
  // Until the line answers, it waits only if something is already running, waiting or held there.
  const line = lineStore.lineRef.current;
  const isBehind = !!(line && line.entries.some(isInLine));
  store.setJobs((all) => [...all, {
    ...freshJob(id, label, opts.stage || null), queued: isBehind,
    render: true, project: key, asking: true, place: 0, held: [], stopped_prompts: [], paused: false,
  }]);
  const result = new Promise((resolve, reject) => {
    lineStore.pending.current.set(id, { resolve, reject, outcome: opts.outcome, onStart: opts.onStart, started: false });
  });
  // A render's body is the one its kind's route takes; the server checks it.
  const body = opts.render.body as BodyOf<"submitRender">["body"];
  api.renders.submit(opts.render.kind, body, label, id, opts.render.host)
    .then(() => { store.change(id, (job) => ({ ...job, asking: false })); lineStore.wakeLine.current(); })
    .catch((error) => {
      // Refused at once (no prompts, no such preset): it never went into the line.
      const wait = lineStore.takePending(id);
      store.forget(id);
      if (wait) wait.reject(error);
    });
  return result;
}

// Poll the job's progress until it settles; one dropped poll is noise, a run of them means the
// server is gone and the bar is frozen, which the title should say rather than imply progress.
function pollProgress(store: JobStore, givingUp: GivingUp, id: string): ReturnType<typeof setInterval> {
  let misses = 0;
  const flag = (isStalled: boolean) => store.change(id, (job) => (job.stalled !== isStalled ? { ...job, stalled: isStalled } : job));
  return setInterval(() => {
    api.progress(id)
      .then((answer) => {
        misses = 0;
        if (!store.live.current.has(id) || !answer.label) return;
        store.change(id, (job) => ({ ...job, phase: answer.phase, done: answer.done, total: answer.total,
          items: answer.items, elapsed_ms: answer.elapsed_ms, stalled: false }));
      })
      .catch(() => {
        if (++misses >= STALL_AFTER) flag(true);
        const giveUp = givingUp.current.get(id);
        if (misses >= GIVE_UP_AFTER && giveUp) giveUp();
      });
  }, POLL_MS);
}

// A request run here: followed by its progress id until it settles.
function trackRequest<T>(store: JobStore, givingUp: GivingUp, label: string, run: (progressId: string) => T | Promise<T>,
  opts: TrackOptions<T>): Promise<T> {
  const id = opts.id || newId();
  store.live.current.add(id);
  if (opts.onId) opts.onId(id);
  store.setJobs((all) => [...all, { ...freshJob(id, label, opts.stage || null), tab: opts.tab ?? null, isSaid: opts.isSaid }]);
  const timer = pollProgress(store, givingUp, id);
  const settle = (result?: T) => {
    clearInterval(timer);
    // A request that failed is asked about with no result, as it always was.
    store.finish(id, opts.stage, opts.outcome ? opts.outcome(result as T) : null);
  };
  let promise: Promise<T>;
  try {
    // Raced with a way out: a request that never answers would otherwise hold its job for
    // ever. The request itself is left to finish or fail on its own.
    const gone = new Promise<never>((_, reject) => {
      givingUp.current.set(id, () => reject(new Error(t("the server stopped answering, so the wait for it was given up"))));
    });
    promise = Promise.race([Promise.resolve(run(id)), gone]);
  } catch (error) {
    settle();
    throw error;
  }
  promise.then(settle, () => settle()).then(() => givingUp.current.delete(id));
  return promise;
}

export function useTrack(store: JobStore, lineStore: LineStore, givingUp: GivingUp): Track {
  // Either overload: with `opts.render` the job goes on the line and `run` is not called.
  const track = (label: string, run: ((progressId: string) => unknown) | null, opts: TrackOptions<unknown> = {}) =>
    ((opts as Partial<RenderTrackOptions<unknown>>).render // a render's options carry it
      ? trackRender(store, lineStore, label, opts as RenderTrackOptions<RenderResult>)
      : trackRequest(store, givingUp, label, run as (progressId: string) => unknown, opts));
  // One body serves both of Track's overloads, which TypeScript cannot check against it.
  return useCallback(track, []) as unknown as Track;
}
