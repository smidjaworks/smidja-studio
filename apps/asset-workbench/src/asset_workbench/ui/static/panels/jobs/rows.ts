// A row of the jobs bar (jobs.tsx), whatever it stands for: a tracked job or a render on the
// line, a dialog's renders, a dialog's task, work the page does itself, a recipe run, a held
// line. Each source builds its rows here (and in dialog_rows.ts, line_rows.ts); the bar draws
// them all as one strip (strip.tsx). Nothing is drawn here.

import { percentOf } from "../../lib/format.js";
import { t, tn } from "../../lib/i18n.js";
import type { JobState } from "../../state/progress_context.js";
import { isCalled, isCutOff, placeText } from "../../state/progress_model.js";
import type { TrackedJob } from "../../state/progress_model.js";
import type { PageWork } from "../../state/page_work.js";
import type { PillCounts } from "../../state/jobs_pill.js";

// Where a row is listed: running on a line or in another place, this page's own, waiting its
// turn on a line, or waiting for the person.
export type RowGroup = "running" | "here" | "waiting" | "you";
export const GROUPS: RowGroup[] = ["running", "here", "waiting", "you"];

// Each group's heading, in the bar and on the jobs page.
export const GROUP_WORDS: Record<RowGroup, () => string> = {
  running: () => t("running"),
  here: () => t("here, on this page"),
  waiting: () => t("waiting on the line"),
  you: () => t("waits for you"),
};

// What a row's dot and bar say, one colour each (docs/design/foundations/colour.md): running,
// waiting its turn, done, held or waiting for the person, failed.
export type RowTone = "running" | "waiting" | "ready" | "held" | "bad";

// What kind of work a row is, as the jobs page's chips sort it: a render (on the render line, a
// dialog's or ended), a recipe run (the recipes line), or any other job or task.
export type RowKind = "render" | "recipe" | "task";
export const KINDS: RowKind[] = ["render", "recipe", "task"];
export const KIND_WORDS: Record<RowKind, () => string> = {
  render: () => t("renders"),
  recipe: () => t("recipes"),
  task: () => t("other work"),
};

export type RowButton = {
  label: string;
  onClick: () => void;
  look?: "text" | "tonal" | "filled";
  title?: string;
  // What a screen reader hears, where the label alone is too short ("pause rendering").
  aria?: string;
  isDisabled?: boolean;
  // The one button that opens what the row stands for (`jstrip-open`).
  isOpener?: boolean;
};

export type JobRow = {
  key: string;
  group: RowGroup;
  tone: RowTone;
  kind: RowKind;
  title: string;
  // Where it is at, under the title: the line it is on, the step, the place in line.
  line: string;
  // How long it has run: as its job says (`clockMs`), or counted here from when it began (`since`).
  clockMs: number | null;
  since: number | null;
  // Its bar: how far in percent, "moving" while that is not known, none for a row that only waits.
  bar: number | "moving" | null;
  // The tracked job it stands for, whose count and time left the strip words (progress_model.ts).
  job: TrackedJob | null;
  buttons: RowButton[];
  // A row hidden while it runs stays in the bar and is left out of the pill's count.
  isCounted: boolean;
};

type RowStart = Pick<JobRow, "key" | "group" | "tone" | "title"> & Partial<JobRow>;

export const rowOf = (row: RowStart): JobRow => ({ kind: "task", line: "", clockMs: null, since: null, bar: null, job: null, buttons: [], isCounted: true, ...row });

// What the page hands a dialog's reopen: how it leaves the jobs page for the place it was opened
// from, so the dialog opens over that place.
export type Leave = () => void;

// What the bar hands a finished render's row (TODO canvas 2026-11-16, R): how many of its jobs'
// renders still wait for review, and the review of just those (shared/run_review.ts).
export type RunReview = { waiting: (jobs: string[]) => number; open: (jobs: string[]) => void };

// "review N →" for a finished render's jobs, while any of what they made waits; none at 0.
export function reviewButton(jobs: string[], review: RunReview): RowButton[] {
  const count = review.waiting(jobs);
  if (!count) return [];
  return [{ label: tn(count, "review {n} →", "review {n} →"), look: "tonal", title: t("review what this run made"), onClick: () => review.open(jobs) }];
}

export { placeText };

const joined = (...parts: string[]): string => parts.filter(Boolean).join(" · ");

// A render's pause or resume and its stop now, as the stage's own panel has them.
export function renderButtons(job: TrackedJob, renders: JobState["renders"]): RowButton[] {
  return [
    job.paused
      ? { label: t("resume"), aria: t("resume rendering"), onClick: () => { renders.resume(); } }
      : { label: t("pause"), title: t("pause after this image"), aria: t("pause rendering"), onClick: () => { renders.pause(); } },
    { label: t("stop now"), aria: t("stop rendering now"), isDisabled: job.cancelling, onClick: () => { renders.abort(job.id); } },
  ];
}

// The line's resume, on a render a restart cut off: it is held until the line goes on.
export const resumeLine = (renders: JobState["renders"]): RowButton => ({
  label: t("resume"), look: "tonal", title: t("carry on, in the order they were asked for"), aria: t("resume rendering"), onClick: () => { renders.resume(); },
});

// A job that has ended and still has something to say: looked at or dismissed, it goes. A render's
// leads with the review of what it made; dismiss then steps down to text.
function endedRow(job: TrackedJob, view: RowButton[], dismiss: () => void, review: RowButton[]): JobRow {
  return rowOf({
    key: job.id, group: "you", tone: job.problem ? "bad" : "ready", kind: job.render ? "render" : "task", title: job.problem || job.label, job,
    buttons: [...review, ...view, { label: t("dismiss"), look: review.length ? "text" : "tonal", onClick: dismiss }],
  });
}

// A tracked job as a row: this page's when its stage is on screen, waiting when its turn has
// not come (held, with the line's resume, when a restart cut it off), else running; ended with
// something to know, it waits for the person.
function trackedRow(job: TrackedJob, state: JobState, review: RunReview): JobRow {
  const { cancel, renders, view, shown } = state;
  const stage = job.stage;
  const isHere = !!stage && stage === shown;
  const viewIt: RowButton[] = stage && view && !isHere ? [{ label: t("view"), onClick: () => view(stage) }] : [];
  if (!job.running) return endedRow(job, viewIt, () => state.dismiss(job.id), job.render ? reviewButton([job.id], review) : []);
  const where = job.render || job.queued ? t("render line") : job.phase || "";
  if (job.queued) {
    const isHeld = isCutOff(job);
    const takeOff: RowButton = isHeld
      ? { label: t("take it off"), title: t("off the line; what it had made stays"), isDisabled: job.cancelling, onClick: () => cancel(job.id) }
      : { label: t("take it off"), title: t("off the line; nothing of it is made"), isDisabled: job.cancelling, onClick: () => cancel(job.id) };
    return rowOf({
      key: job.id, group: "waiting", tone: isHeld ? "held" : "waiting", kind: job.render || job.queued ? "render" : "task", title: job.label, line: joined(where, placeText(job.place, isHeld)),
      buttons: [...(isHeld ? [resumeLine(renders)] : []), takeOff],
    });
  }
  // A describe or a split on the line stops at once; it has no image to pause after.
  const isRender = job.render && !isCalled(job.entry);
  const controls = isRender ? renderButtons(job, renders) : [{ label: t("stop"), isDisabled: job.cancelling, onClick: () => cancel(job.id) }];
  const standing = standingWord(job);
  return rowOf({
    key: job.id, group: isHere ? "here" : "running", tone: standing ? "held" : "running", kind: job.render ? "render" : "task", title: standing ? `${job.label} · ${standing}` : job.label, line: where, job,
    clockMs: job.elapsed_ms, bar: job.total ? percentOf(job.done, job.total) : "moving", buttons: [...controls, ...viewIt],
  });
}

// Why a running job stands, in its one word (docs/design/foundations/voice.md): paused by you, or
// waiting for ComfyUI to answer again; null while it goes.
const standingWord = (job: TrackedJob): string | null =>
  (job.paused ? t("paused") : job.isWaitingForComfy ? t("waits for ComfyUI") : null);

// The tracked jobs that are no dialog's or task's own (`owned`: those have a row of their own).
export function trackedRows(state: JobState, owned: ReadonlySet<string>, review: RunReview): JobRow[] {
  return state.jobs.filter((job) => !owned.has(job.id)).map((job) => trackedRow(job, state, review));
}

// Work the page does itself (state/page_work.ts): always this page's, stopped only where it can stop.
export function workRows(works: PageWork[]): JobRow[] {
  return works.map((work) => rowOf({
    key: "work:" + work.id, group: "here", tone: "running", title: work.label,
    line: joined(work.detail, work.total ? `${work.done} / ${work.total}` : ""),
    since: work.startedAt, bar: work.total ? percentOf(work.done, work.total) : "moving",
    buttons: [
      ...(work.open ? [{ ...work.open, isOpener: true }] : []),
      ...(work.stop ? [{ label: t("stop"), title: t("it ends after the step it is on"), isDisabled: work.stopping, onClick: work.stop }] : []),
    ],
  }));
}

// What the pill says of the rows: how many run (on a line or here), wait their turn and wait for
// the person, whether one failed, and the first running row's bar for its ring.
export function countsOf(rows: JobRow[]): PillCounts {
  const counted = rows.filter((row) => row.isCounted);
  const running = counted.filter((row) => row.group === "running" || row.group === "here");
  return {
    running: running.length,
    waiting: counted.filter((row) => row.group === "waiting").length,
    you: counted.filter((row) => row.group === "you").length,
    isBad: counted.some((row) => row.tone === "bad"),
    isHeld: counted.some((row) => row.tone === "held"),
    percent: running.length ? running[0].bar : null,
  };
}
