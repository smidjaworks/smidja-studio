// What the progress provider (state/progress.tsx) holds and says, apart from the hooks: a job's
// shape, the times and lines the strip and the stages show, and how the render line's answer
// turns into the jobs the page follows. Pure, so the strip's words can be checked without a job.

import { joined, pad, percentOf } from "../lib/format.js";
import { errorText, locale, t } from "../lib/i18n.js";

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
  // Said by whoever tracks it, never by a working toast.
  isSaid?: boolean;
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
  // ComfyUI stopped answering while the render waits on it: it goes on when ComfyUI is back.
  isWaitingForComfy?: boolean;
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
const RATE_AFTER_MS = 3000; // how long a job runs before its rate is worth trusting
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
  return joined(job.phase, job.elapsed_ms ? clock(job.elapsed_ms) : "");
}

// What a render's entry says of how it went; a describe's or a split's answer is none of that.
export const renderResultOf = (entry: RenderEntry): Schema<"RenderEntryResult"> =>
  (isCalled(entry) ? null : entry.result as Schema<"RenderEntryResult"> | null) || {};

export function answerOf(entry: RenderEntry): RenderResult {
  const result = renderResultOf(entry);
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

// The generate tab a render is filed in: the first for one from before tabs (no `tab`), none (null)
// for a render asked again of an asset under no prompt of this game.
export const entryTab = (entry: Pick<RenderEntry, "tab">): string | null => (entry.tab === undefined ? "1" : entry.tab);

// Still to finish: waiting its turn, running now, or cut off by a restart and held until the line
// is resumed (the server's tab guard counts the same three).
export const isInLine = (entry: Pick<RenderEntry, "state">): boolean =>
  entry.state === "waiting" || entry.state === "running" || entry.state === "interrupted";
// Cut off by a restart: it has no place in the line until the line is resumed.
export const isCutOff = (job: Pick<TrackedJob, "entry">): boolean => job.entry?.state === "interrupted";
// Work that is no render but waits its turn on the line all the same (a describe, a split, the voice
// server's): it shows on no stage of its own, and stops at once, with no image to finish first.
const CALLED: ReadonlyArray<string> = ["describe", "split", "cast", "record", "effect"];
// The voice server's: voices made for a character, its lines recorded, or sound effects made.
const BY_VOICE_SERVER: ReadonlyArray<string> = ["cast", "record", "effect"];
export const isVoiceWork = (entry: Pick<RenderEntry, "kind"> | null | undefined): boolean => BY_VOICE_SERVER.includes(entry?.kind ?? "");
export const isEffectWork = (entry: Pick<RenderEntry, "kind"> | null | undefined): boolean => entry?.kind === "effect";
// Why an entry failed, in the page's words when the server could say it (`failure`).
export const whyFailed = (entry: Pick<RenderEntry, "failure" | "error">): string =>
  (entry.failure ? errorText(entry.failure) : entry.error) || t("unknown error");
export const isCalled = (entry: Pick<RenderEntry, "kind"> | undefined): boolean => CALLED.includes(entry?.kind ?? "");

// A place in a line, as renders and the jobs page say it; one a restart cut off has no place until the line goes on.
export const placeText = (place: number | undefined, isHeld: boolean): string =>
  (isHeld ? t("cut off by a restart") : place ? t("number {n} in line", { n: place }) : t("waiting"));

// Where a job is at, in a few words: its place while it waits its turn on the line, else its phase.
export const stepText = (job: TrackedJob | null): string | null =>
  (job && job.queued ? placeText(job.place, isCutOff(job)) : job ? job.phase : null);

// A render of the line the page follows like its own (asked for in another tab, by a refine loop,
// or before a reload).
function adoptedJob(entry: RenderEntry, key: string | null, place: number): TrackedJob {
  return {
    // The voice server's work is the sound place's; other work that is no render shows on no stage
    // of its own: the jobs page is where it is followed.
    ...freshJob(entry.id, entry.label, isVoiceWork(entry) ? "sound" : isCalled(entry) ? null : "generate"), queued: entry.state !== "running",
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
      cancelling: job.cancelling || own.cancelled, holding: own.paused, isWaitingForComfy: !!own.waiting_for_comfy,
    } : {}),
  };
}

// The renders in `line` the page does not follow yet and has not seen end.
export function toAdopt(line: RenderLine, isFollowed: (id: string) => boolean): RenderEntry[] {
  return line.entries.filter((entry) => isInLine(entry) && !isFollowed(entry.id));
}

// Every job, after the line of project `key` answered: a job followed by its own id that put a
// render in the line (a refine step) or a describe (a likeness check, a describe dialog) waits
// when that waits, with its place, the rest of it (phase, done) staying its own to report; the
// line's renders take what it says; `adopted` ones join.
export function jobsAfterLine(all: TrackedJob[], line: RenderLine, key: string | null, adopted: RenderEntry[]): TrackedJob[] {
  const entries = new Map(line.entries.map((entry) => [entry.id, entry]));
  const waitingIds = line.entries.filter((entry) => entry.state === "waiting").map((entry) => entry.id);
  const placeOf = (id: string) => waitingIds.indexOf(id) + 1;
  const next = all.map((job) => {
    const entry = entries.get(job.id);
    if (!job.render) {
      const isQueued = !!(job.running && entry && entry.state === "waiting");
      const place = isQueued ? placeOf(job.id) : 0;
      return job.queued !== isQueued || (job.place ?? 0) !== place ? { ...job, queued: isQueued, place } : job;
    }
    if (job.project !== key || !entry) return job;
    return lineJob(job, entry, line, placeOf(job.id));
  });
  return [...next, ...adopted.map((entry) => adoptedJob(entry, key, placeOf(entry.id)))];
}

// Why the render line is held ("restarted" or "comfy"), what is left in it, and the render cut off.
export function heldOf(line: RenderLine | null) {
  const heldBy = line && line.paused && (line.reason === "restarted" || line.reason === "comfy") ? line.reason : null;
  const leftOver = heldBy && line ? line.entries.filter((entry) => entry.state === "waiting" || entry.state === "interrupted") : [];
  const cutOff = leftOver.find((entry) => entry.state === "interrupted");
  const cutOffLeft = cutOff ? (cutOff.items || []).filter((item) => item.status === "queued" || item.status === "running").length : 0;
  return { heldBy, leftOver, cutOff, cutOffLeft };
}

// What the strip says about a job, kept apart from the markup so it can be checked
// without a running job. idleMs is how long the count has stood still.
export function stripDetail(job: TrackedJob | null, idleMs: number) {
  if (!job) return { detail: "", slow: false, percent: 0, known: false };
  const isKnown = job.total != null && job.total > 0;
  const isCounted = job.running && isKnown && job.items.length === 0;
  const isSlow = isCounted && !job.stalled && idleMs >= SLOW_AFTER_MS;
  const percent = percentOf(job.done, job.total);
  let detail = "";
  if (job.running && isKnown) {
    detail = countText(job);
    if (isCounted && job.done > 0 && job.elapsed_ms >= RATE_AFTER_MS) {
      const left = (job.elapsed_ms * ((job.total as number) - job.done)) / job.done; // known: total > 0
      detail += " · " + t("{percent}% · about {left} left", { percent, left: clock(left) });
    }
    if (isSlow) detail += " · " + t("nothing new for {n} s", { n: Math.round(idleMs / 1000) });
  }
  // A dropped connection is waited out: the render stands, it has not failed.
  if (job.running && job.isWaitingForComfy) detail = joined(detail, t("waits for ComfyUI"));
  return { detail, slow: isSlow, percent, known: isKnown };
}

// Which of a render's parts it is on, named for what the pipeline makes (the server says so on
// every part): a clip, a track, else an image.
function atText(job: TrackedJob, total: number): string {
  const media = job.items.find((item) => item.media)?.media;
  const at = { at: Math.min(job.done + 1, total), total };
  return media === "video" ? t("clip {at} / {total}", at) : media === "audio" ? t("track {at} / {total}", at) : t("image {at} / {total}", at);
}

// How far a counted job is: a render's image and step, or a plain count.
function countText(job: TrackedJob): string {
  const total = job.total as number; // only asked while the total is known
  const failed = job.items.filter((item) => item.status === "failed").length;
  const running = job.items.find((item) => item.status === "running");
  if (!job.items.some((item) => "image_index" in item)) {
    return `${job.done.toLocaleString(locale ?? "en-US")} / ${total.toLocaleString(locale ?? "en-US")}`;
  }
  return (job.paused ? t("paused at {done} / {total}", { done: job.done, total }) : atText(job, total) +
    (running && running.steps ? " · " + t("step {step} / {steps}", { step: running.step, steps: running.steps }) : "")) +
    (failed ? " · " + t("{n} failed", { n: failed }) : "");
}
