// What the strip and the jobs say of a job, and how the render line's answer turns into the jobs
// the page follows (state/progress_model.ts).

import assert from "node:assert/strict";
import { test } from "node:test";
import { answerOf, clock, entryTab, freshJob, heldOf, isInLine, jobLine, jobsAfterLine, stepText, stripDetail, toAdopt } from "../../../src/asset_workbench/ui/static/state/progress_model.js";
import type { JobItem, RenderEntry, RenderLine, TrackedJob } from "../../../src/asset_workbench/ui/static/state/progress_model.js";

const jobOf = (more: Partial<TrackedJob> = {}): TrackedJob => ({ ...freshJob("j", "measuring", null), ...more });
const item = (status: JobItem["status"], more: Partial<JobItem> = {}): JobItem => ({ index: 0, prompt_index: 0, image_index: 0, status, ...more });
const measuring = jobOf({ total: 1280, done: 412, elapsed_ms: 40000 });
const saidOf = (more: Partial<TrackedJob>, idleMs = 0): string => stripDetail({ ...measuring, ...more }, idleMs).detail;

test("a counted job says its percent, the time left and when nothing new came for a while", () => {
  assert.deepEqual(stripDetail(measuring, 1000), { detail: "412 / 1,280 · 32% · about 01:24 left", slow: false, percent: 32, known: true });
  const stuck = stripDetail(measuring, 21000);
  assert.equal(stuck.slow, true);
  assert(stuck.detail.endsWith("nothing new for 21 s"));
  // One known to have lost its server is stalled, which the strip says apart.
  assert.equal(stripDetail({ ...measuring, stalled: true }, 21000).slow, false);
});

test("no time is promised too early to trust the rate", () => {
  assert.equal(saidOf({ elapsed_ms: 1500 }), "412 / 1,280");
  assert.equal(saidOf({ done: 0 }), "0 / 1,280");
});

test("a job with no total, an ended one and none at all say nothing", () => {
  assert.deepEqual(stripDetail(null, 0), { detail: "", slow: false, percent: 0, known: false });
  assert.equal(saidOf({ total: null }), "");
  assert.equal(stripDetail({ ...measuring, total: 0 }, 21000).known, false);
  assert.equal(saidOf({ running: false }), "");
});

test("a render says its image and step, and is never slow", () => {
  // It legitimately spends longer than 20 s on one image.
  const rendering = { ...measuring, total: 8, done: 2, items: [item("running", { step: 7, steps: 20 })] };
  assert.deepEqual(stripDetail(rendering, 60000), { detail: "image 3 / 8 · step 7 / 20", slow: false, percent: 25, known: true });
  assert.equal(saidOf({ total: 8, done: 2, items: [item("failed"), item("failed"), item("queued")] }), "image 3 / 8 · 2 failed");
  assert.equal(saidOf({ total: 8, done: 2, paused: true, items: [item("queued")] }), "paused at 2 / 8");
  // The last one done is not a ninth of eight.
  assert.equal(saidOf({ total: 8, done: 8, items: [item("done")] }), "image 8 / 8");
  assert.equal(saidOf({ total: 8, done: 2, isWaitingForComfy: true, items: [item("running")] }), "image 3 / 8 · waits for ComfyUI");
});

test("a clip and a track are counted as what they are", () => {
  const of = (media: JobItem["media"]): string =>
    saidOf({ done: 1, total: 3, elapsed_ms: 0, items: (["done", "running", "queued"] as const).map((status) => item(status, { media })) });
  assert.deepEqual([of("video"), of("audio"), of("image")], ["clip 2 / 3", "track 2 / 3", "image 2 / 3"]);
});

test("a time reads as minutes and seconds", () => {
  assert.deepEqual([0, 999, 59_499, 59_500, 3_600_000, -5, null].map((ms) => clock(ms)), ["00:00", "00:01", "00:59", "01:00", "60:00", "00:00", "00:00"]);
  assert.equal(jobLine({ phase: "packing", elapsed_ms: 12000 }), "packing · 00:12");
  assert.equal(jobLine({ phase: "packing", elapsed_ms: 0 }), "packing");
});

const entryOf = (id: string, state: RenderEntry["state"], more: Partial<RenderEntry> = {}): RenderEntry =>
  ({ id, kind: "queue", body: {}, label: id, state, ...more });
const lineOf = (entries: RenderEntry[], more: Partial<RenderLine> = {}): RenderLine =>
  ({ paused: false, reason: null, running: null, entries, progress: null, ...more });
const LINE = lineOf([entryOf("old", "done"), entryOf("now", "running"), entryOf("cut", "interrupted"), entryOf("next", "waiting"), entryOf("later", "waiting")], { running: "now" });
const render = (id: string, more: Partial<TrackedJob> = {}): TrackedJob => jobOf({ id, render: true, project: "fox", ...more });

test("a render says its place among those that wait, one cut off by a restart having none", () => {
  const jobs = jobsAfterLine(["now", "cut", "next", "later"].map((id) => render(id)), LINE, "fox", []);
  assert.deepEqual(jobs.map((job) => [job.queued, job.place]), [[false, 0], [true, 0], [true, 1], [true, 2]]);
  assert.deepEqual(jobs.slice(1).map(stepText), ["cut off by a restart", "number 1 in line", "number 2 in line"]);
});

test("the line's progress is the running render's alone", () => {
  const progress: RenderLine["progress"] = {
    label: "rendering", phase: "running KSampler", done: 2, total: 8, items: [], error: null, cancelled: true, elapsed_ms: 900,
    paused: false, aborted: false, held: [1], stopped_prompts: [], waiting_for_comfy: false,
  };
  const [now, next] = jobsAfterLine([render("now"), render("next")], { ...LINE, progress }, "fox", []);
  assert.deepEqual([now.phase, now.done, now.total, now.held, now.cancelling], ["running KSampler", 2, 8, [1], true]);
  assert.deepEqual([next.phase, next.done, next.cancelling], [null, 0, false]);
});

test("another project's render, one the line lets go and a job that is no render are left as they are", () => {
  const jobs = [render("next", { project: "imp" }), render("gone"), jobOf({ id: "j", place: 0 })];
  jobsAfterLine(jobs, LINE, "fox", []).forEach((job, at) => assert.equal(job, jobs[at]));
});

test("a job that put a render in the line waits while that waits, its own progress kept", () => {
  const step = jobOf({ id: "next", phase: "asking the writer", done: 1 });
  const [waiting] = jobsAfterLine([step], LINE, "fox", []);
  assert.deepEqual([waiting.queued, waiting.place, waiting.phase, waiting.done], [true, 1, "asking the writer", 1]);
  const [going] = jobsAfterLine([waiting], lineOf([entryOf("next", "running")]), "fox", []);
  assert.deepEqual([going.queued, going.place], [false, 0]);
});

test("a render asked for elsewhere joins once, on generate; a describe on no stage", () => {
  const adopted = toAdopt(LINE, (id) => id === "next");
  assert.deepEqual(adopted.map((entry) => entry.id), ["now", "cut", "later"]);
  const described = entryOf("d", "waiting", { kind: "describe" });
  const jobs = jobsAfterLine([], lineOf([entryOf("now", "running"), described]), "fox", [entryOf("now", "running"), described]);
  assert.deepEqual(jobs.map((job) => [job.stage, job.queued, job.place]), [["generate", false, 0], [null, true, 1]]);
});

test("a held line says why, what is left and how much of the render cut off", () => {
  const cut = entryOf("cut", "interrupted", { items: [{ status: "done" }, { status: "running" }, { status: "queued" }] });
  const held = heldOf(lineOf([entryOf("old", "done"), cut, entryOf("next", "waiting")], { paused: true, reason: "restarted" }));
  assert.deepEqual([held.heldBy, held.leftOver.map((entry) => entry.id), held.cutOff?.id, held.cutOffLeft], ["restarted", ["cut", "next"], "cut", 2]);
  // Paused on purpose is not held.
  for (const line of [null, LINE, lineOf([cut], { paused: true, reason: "asked" })]) {
    assert.deepEqual(heldOf(line), { heldBy: null, leftOver: [], cutOff: undefined, cutOffLeft: 0 });
  }
});

test("an entry says its tab, whether it is in the line and what it made", () => {
  assert.deepEqual([entryTab({}), entryTab({ tab: null }), entryTab({ tab: "3" })], ["1", null, "3"]);
  assert.deepEqual(LINE.entries.map(isInLine), [false, true, true, true, true]);
  const nothing = { run_image_ids: [], failed_count: 0, stopped: false, aborted: 0, not_rendered: 0, skipped: [] };
  assert.deepEqual(answerOf(entryOf("a", "failed")), nothing);
  assert.deepEqual(answerOf(entryOf("a", "done", { result: { run_image_ids: ["x"], failed: 1 } })), { ...nothing, run_image_ids: ["x"], failed_count: 1 });
  // A describe's answer is words, not renders.
  assert.deepEqual(answerOf(entryOf("a", "done", { kind: "describe", result: { stopped: true } })), nothing);
});
