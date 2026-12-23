// What a job panel says about a render, worked out from the job state state/progress.tsx polls:
// the counts, the title, each prompt's chip, the time left, a waiting render's words. Pure, so
// the panels (job_render.tsx, job_result.tsx, jobpanel.tsx) only draw it.

import { pad } from "../lib/format.js";
import { t, tn } from "../lib/i18n.js";

// Shown when the server has stopped answering the progress poll, so a frozen bar
// is not mistaken for a slow render.
export const LOST = t("Lost contact with the workbench…");

// One image of a render, as the render line says it.
export type RenderItem = {
  index: number;
  status: string;
  prompt_index: number;
  image_index: number;
  image_id?: string;
  seed?: number | null;
  error?: string;
  node?: string | null;
  step?: number;
  steps?: number | null;
  media?: string | null;
};

// A job the provider follows (state/progress.tsx): a render's items and the line's state of it.
export type Job = {
  id: string;
  label: string;
  items: RenderItem[];
  elapsed_ms: number;
  total?: number | null;
  done?: number;
  phase?: string | null;
  held?: number[];
  stopped_prompts?: number[];
  paused?: boolean;
  stalled?: boolean;
  aborting?: boolean;
  cancelling?: boolean;
};

// A prompt of the batch, as the rows name it; `source` is the picture a clip prompt was written from.
export type JobPrompt = { label: string; prompt: string; source?: { prompt?: string | null } | null };

// The segment class of each status.
export const SEGMENT: Record<string, string> = { done: "ok", failed: "fail", running: "run", queued: "wait", held: "hold", aborted: "abort", skipped: "skip" };

// How many of a render's items are over, however they ended.
export const endedCount = (items: ReadonlyArray<{ status?: string | null }>): number =>
  items.filter((item) => item.status !== "queued" && item.status !== "running").length;

// How long is left, from how long the finished ones took; null until one has finished.
export function eta(items: ReadonlyArray<RenderItem>, elapsed: number): number | null {
  const finished = items.filter((item) => item.status === "done" || item.status === "failed").length;
  if (!finished) return null;
  const left = items.filter((item) => item.status === "queued" || item.status === "running").length;
  return (elapsed / finished) * left;
}

// A queued image of a held prompt waits for it to be let go.
export const statusIn = (job: Job) => (item: RenderItem): string =>
  (item.status === "queued" && (job.held || []).includes(item.prompt_index) ? "held" : item.status);

const countOf = (items: ReadonlyArray<RenderItem>, status: string) => items.filter((item) => item.status === status).length;

// The counts a running render's head, stats and legend say.
export function renderCounts(job: Job) {
  const items = job.items;
  const statusOf = statusIn(job);
  const running = items.find((item) => item.status === "running");
  const isPaused = !!job.paused;
  return {
    finished: items.filter((item) => ["done", "failed", "aborted", "skipped"].includes(item.status)).length,
    failed: countOf(items, "failed"),
    rendered: countOf(items, "done"),
    cut: countOf(items, "aborted"),
    running,
    held: items.filter((item) => statusOf(item) === "held").length,
    queued: items.filter((item) => statusOf(item) === "queued").length,
    isPaused,
    // Paused while ComfyUI is still on an image: it holds once that one is done.
    isPausing: isPaused && !!running,
  };
}

export type RenderCounts = ReturnType<typeof renderCounts>;

// What a running render's head says.
export function renderTitle(job: Job, counts: RenderCounts): string {
  const { rendered, isPaused, isPausing } = counts;
  const total = job.items.length;
  return job.stalled ? LOST
    : job.aborting ? t("Stopping now…")
    : job.cancelling ? t("Stopping after this image…")
    : isPausing ? t("Pausing after this image: {n} of {count} rendered", { n: rendered, count: total })
    : isPaused ? t("Paused: {n} of {count} rendered", { n: rendered, count: total })
    : tn(total || job.total || 0, "Rendering {n} image", "Rendering {n} images");
}

// How one prompt of a running render stands.
export function promptState(tiles: ReadonlyArray<RenderItem>, isHeld: boolean, isStopped: boolean) {
  const doneCount = countOf(tiles, "done");
  const failCount = countOf(tiles, "failed");
  const isLive = tiles.some((tile) => tile.status === "running");
  const isOpen = tiles.some((tile) => tile.status === "queued" || tile.status === "running");
  const total = tiles.length;
  const label = isStopped ? t("{n} / {count}, stopped", { n: doneCount, count: total })
    : failCount ? t("{n} / {count}, {failed} failed", { n: doneCount, count: total, failed: failCount })
    : isHeld ? t("held")
    : isLive ? t("rendering") : doneCount === total && total ? t("{n} / {count} rendered", { n: doneCount, count: total })
    : doneCount ? `${doneCount} / ${total}` : t("waiting");
  const chip = failCount ? "fail" : isHeld ? "hold" : isLive ? "run" : doneCount && !isStopped ? "ok" : "";
  return { isLive, isOpen, label, chip };
}

// An image a finished render made.
export type RunImage = { id: string; prompt_index: number; prompt: string; seed?: number | null; starred?: boolean | null; media?: string | null };
// An image that failed, and one a stop left unmade (interrupted, or never sent), with its seed.
export type FailedImage = { index: number; prompt_index: number; image_index: number; error?: string };
export type UnfinishedImage = { prompt_index: number; image_index: number; seed?: number | null; aborted?: boolean };

// What a finished or stopped render's head says.
export function resultTitle(images: ReadonlyArray<RunImage>, failed: number, wanted: number, isStopped: boolean): string {
  if (isStopped) return t("Stopped: {n} of {count} rendered", { n: images.length, count: wanted });
  if (failed) return t("Rendered {n} of {count}: {failed} failed", { n: images.length, count: images.length + failed, failed });
  const promptCount = new Set(images.map((image) => image.prompt_index)).size;
  return t("Rendered {images} from {prompts}", {
    images: tn(images.length, "{n} image", "{n} images"), prompts: tn(promptCount, "{n} prompt", "{n} prompts"),
  });
}

// The chip on a finished prompt's row.
export function resultChip(made: number, failed: number, left: number): string {
  const total = made + failed + left;
  return failed ? t("{n} / {count}, {failed} failed", { n: made, count: total, failed })
    : left && !made ? t("not started")
    : left ? t("{n} / {count}, stopped", { n: made, count: total })
    : t("{n} / {count} rendered", { n: made, count: total });
}

// A render waiting on the line, as the provider holds it.
export type WaitingJob = {
  id: string;
  label: string;
  cancelling?: boolean;
  entry?: { kind: string; state?: string; label?: string; asked_at?: string | null; body?: WaitingBody | null } | null;
};
type WaitingBody = { images_per_prompt?: number; items?: unknown[]; count?: number; indices?: number[] };

// What a waiting render is, in a few words, from what it was asked with.
export function waitingLabel(job: WaitingJob): string {
  const entry = job.entry;
  if (!entry) return job.label;
  const body = entry.body || {};
  if (entry.kind === "queue") return t("Render every prompt × {n}", { n: body.images_per_prompt || 1 });
  if (entry.kind === "retry") return tn((body.items || []).length, "Render {n} failed image again", "Render {n} failed images again");
  if (entry.kind === "more") return t("More like this × {n}", { n: body.count || 8 });
  if (entry.kind === "prompts") return entry.label && entry.label.startsWith("refine")
    ? entry.label : t("Render prompt {which} × {n}", { which: (body.indices || []).map((index) => pad(index + 1)).join(", "), n: body.count || 1 });
  if (entry.kind === "items") return t("The rest of an interrupted render · {n} images", { n: (body.items || []).length });
  return job.label;
}
