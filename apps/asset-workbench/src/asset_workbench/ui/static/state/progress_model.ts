// What the progress provider (state/progress.tsx) holds and says, apart from the hooks: a job's
// shape, the times and lines the strip and the stages show, and how the render line's answer
// turns into the jobs the page follows. Pure, so the strip's words can be checked without a job.

import { pad, percentOf } from "../lib/format.js";
import { locale, t } from "../lib/i18n.js";

export type JobItem = Schema<"JobItem">;
export type RenderEntry = Schema<"RenderEntry">;
export type RenderLine = Schema<"RenderLine">;

// A job the page follows: a tracked request, or a render in the open project's line.
export type TrackedJob = {
  id: string;
  label: string;
  stage: string | null;
  tab?: string | null;
  running: boolean;
  queued: boolean;
  cancelling: boolean;
  aborting?: boolean;
  phase: string | null;
  done: number;
  total: number | null;
  items: JobItem[];
  elapsed_ms: number;
  problem: string | null;
  stalled?: boolean;
  // A render's, from the line.
  render?: boolean;
  project?: string | null;
  asking?: boolean;
  adopted?: boolean;
  entry?: RenderEntry;
  place?: number;
  held?: number[];
  stopped_prompts?: number[];
  paused?: boolean;
  holding?: boolean;
  aborted?: boolean;
};

// What a render's entry says it made, in the shape the render routes answer with.
export type RenderResult = {
  run_image_ids: string[];
  failed_count: number;
  stopped: boolean;
  aborted: number;
  not_rendered: number;
  skipped: string[];
};

const SLOW_AFTER_MS = 20000;
export const ENDED = ["done", "failed", "stopped"];

export function newId(): string {
  return typeof crypto.randomUUID === "function"
    ? crypto.randomUUID()
    : Date.now().toString(36) + Math.random().toString(36).slice(2);
}

export function clock(ms: number | null | undefined): string {
  const seconds = Math.max(0, Math.round((ms || 0) / 1000));
  return pad(Math.floor(seconds / 60)) + ":" + pad(seconds % 60);
}

// A running job's line: its phase and how long it has run, "packing · 00:12".
export function jobLine(job: Pick<TrackedJob, "phase" | "elapsed_ms">): string {
  return [job.phase, job.elapsed_ms ? clock(job.elapsed_ms) : ""].filter(Boolean).join(" · ");
}

export function answerOf(entry: RenderEntry): RenderResult {
  const result = entry.result || {};
  return {
    run_image_ids: result.run_image_ids || [],
    failed_count: result.failed || 0,
    stopped: !!result.stopped,
    aborted: result.aborted || 0,
    not_rendered: result.not_rendered || 0,
    skipped: result.skipped || [],
  };
}

// A wait ended because the job will not finish here; `cancelled` says it was no failure.
export const cancelled = (text: string): Error & { cancelled: true } =>
  Object.assign(new Error(text), { cancelled: true as const });

// A job just asked for, before anything is known of it.
export const freshJob = (id: string, label: string, stage: string | null): TrackedJob => ({
  id, label, stage, running: true, queued: false, cancelling: false,
  phase: null, done: 0, total: null, items: [], elapsed_ms: 0, problem: null,
});

// Waiting its turn or running now.
const isInLine = (entry: RenderEntry): boolean => entry.state === "waiting" || entry.state === "running";

// A render of the line the page follows like its own (asked for in another tab, by a refine loop,
// or before a reload).
function adoptedJob(entry: RenderEntry, key: string | null, place: number): TrackedJob {
  return {
    ...freshJob(entry.id, entry.label, "generate"), queued: entry.state === "waiting",
    render: true, project: key, adopted: true, entry, place, held: [], stopped_prompts: [], paused: false,
  };
}

// A followed render, as the line now says it is.
function lineJob(job: TrackedJob, entry: RenderEntry, line: RenderLine, place: number): TrackedJob {
  const isRunning = entry.state === "running";
  const own = isRunning && line.progress && line.running === job.id ? line.progress : null;
  return {
    ...job,
    queued: entry.state === "waiting" || entry.state === "interrupted",
    place, entry, paused: isRunning && line.paused, stalled: false,
    ...(own ? {
      phase: own.phase, done: own.done, total: own.total, items: own.items, elapsed_ms: own.elapsed_ms,
      held: own.held || [], stopped_prompts: own.stopped_prompts || [], aborted: own.aborted,
      cancelling: job.cancelling || own.cancelled, holding: own.paused,
    } : {}),
  };
}

// The renders in `line` the page does not follow yet and has not seen end.
export function toAdopt(line: RenderLine, isFollowed: (id: string) => boolean): RenderEntry[] {
  return line.entries.filter((entry) => isInLine(entry) && !isFollowed(entry.id));
}

// Every job, after the line of project `key` answered: a job followed by its own id that put a
// render in the line (a refine step) waits when its render waits, the rest of it (phase, done)
// staying its own to report; the line's renders take what it says; `adopted` ones join.
export function jobsAfterLine(all: TrackedJob[], line: RenderLine, key: string | null, adopted: RenderEntry[]): TrackedJob[] {
  const entries = new Map(line.entries.map((entry) => [entry.id, entry]));
  const waitingIds = line.entries.filter((entry) => entry.state === "waiting").map((entry) => entry.id);
  const placeOf = (id: string) => waitingIds.indexOf(id) + 1;
  const next = all.map((job) => {
    const entry = entries.get(job.id);
    if (!job.render) {
      const isQueued = !!(job.running && entry && entry.state === "waiting");
      return job.queued !== isQueued ? { ...job, queued: isQueued, place: placeOf(job.id) } : job;
    }
    if (job.project !== key || !entry) return job;
    return lineJob(job, entry, line, placeOf(job.id));
  });
  return [...next, ...adopted.map((entry) => adoptedJob(entry, key, placeOf(entry.id)))];
}

// What the strip says about a job, kept apart from the markup so it can be checked
// without a running job. idleMs is how long the count has stood still.
export function stripDetail(job: TrackedJob, idleMs: number) {
  const isKnown = job.total != null && job.total > 0;
  const isCounted = job.running && isKnown && job.items.length === 0;
  const isSlow = isCounted && !job.stalled && idleMs >= SLOW_AFTER_MS;
  const percent = percentOf(job.done, job.total);
  let detail = "";
  if (job.running && isKnown) {
    detail = countText(job);
    // Only a rate worth trusting: a few seconds in, and some progress made.
    if (isCounted && job.done > 0 && job.elapsed_ms >= 3000) {
      const left = (job.elapsed_ms * ((job.total as number) - job.done)) / job.done; // known: total > 0
      detail += " · " + t("{percent}% · about {left} left", { percent, left: clock(left) });
    }
    if (isSlow) detail += " · " + t("nothing new for {n} s", { n: Math.round(idleMs / 1000) });
  }
  return { detail, slow: isSlow, percent, known: isKnown };
}

// How far a counted job is: a render's image and step, or a plain count.
function countText(job: TrackedJob): string {
  const total = job.total as number; // only asked while the total is known
  const failed = job.items.filter((item) => item.status === "failed").length;
  const running = job.items.find((item) => item.status === "running");
  if (!job.items.some((item) => "image_index" in item)) {
    return `${job.done.toLocaleString(locale ?? "en-US")} / ${total.toLocaleString(locale ?? "en-US")}`;
  }
  return (job.paused ? t("paused at {done} / {total}", { done: job.done, total }) : t("image {at} / {total}", { at: Math.min(job.done + 1, total), total }) +
    (running && running.steps ? " · " + t("step {step} / {steps}", { step: running.step, steps: running.steps }) : "")) +
    (failed ? " · " + t("{n} failed", { n: failed }) : "");
}

// What the title bar's pill says: the job it stands for (one that needs a look, else the one
// running, else the first) and its words.
export function pillOf(strips: TrackedJob[]) {
  const first = strips.find((job) => job.problem) || strips.find((job) => job.running && !job.queued) || strips[0];
  const isKnown = first.total != null && first.total > 0;
  const text = first.problem ? t("needs a look") : first.queued ? `${first.label} · ${t("waiting")}`
    : first.paused ? `${first.label} · ${t("paused")}` : isKnown ? `${first.label} ${first.done} / ${first.total}` : first.label;
  return {
    first, text, isKnown,
    isBad: strips.some((job) => job.problem),
    percent: percentOf(first.done, first.total),
    more: strips.length - 1,
  };
}
