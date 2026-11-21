// What the stepper and the rail say about the open project: which steps are done, the line
// under each, the steps that need a look or are not ready, the rail's counts and generate's
// hand-off to the assets. Pure, from the project's state, its events and the review count.

import { t, tn } from "../lib/i18n.js";
import { BUILD_STEPS } from "./steps.js";
import type { Studio } from "./projects.js";
import type { ActivityEvent } from "../shared/use_events.js";

export type Badge = { count: number; title: string };

// The build steps saved for the open frame set, by the activity events that say so.
function builtSteps(studio: Studio | null, events: ReadonlyArray<ActivityEvent>): string[] {
  const activeSet = studio?.build?.active ?? null;
  return BUILD_STEPS.filter((step) =>
    events.some((event) => event.kind === step.event && event.set === activeSet && activeSet !== null),
  ).map((step) => step.id);
}

export function doneSteps(studio: Studio | null, events: ReadonlyArray<ActivityEvent>, pipeline: string | null): Set<string> {
  const stages = studio?.stages;
  return new Set(
    [
      pipeline && "pipeline",
      (stages?.prompts?.count || 0) > 0 && "prompts",
      (stages?.generate?.count || 0) > 0 && "generate",
      ...builtSteps(studio, events),
    ].filter((step): step is string => !!step),
  );
}

// One line under each step saying what it holds, so the band reads as a summary (the pipeline's
// own line, with its kind, is drawn by the stepper's part).
export function stepNotes(studio: Studio | null, done: ReadonlySet<string>): Record<string, string> {
  const stages = studio?.stages;
  const prompts = stages?.prompts?.count || 0;
  const images = stages?.generate?.count || 0;
  const failed = stages?.generate?.failed || 0;
  const frames = studio?.build?.sets?.find((set) => set.name === studio.build.active);
  const notes: Record<string, string> = {
    prompts: prompts > 0 ? tn(prompts, "{n} prompt", "{n} prompts") : t("none yet"),
    generate: failed > 0 ? t("{n} failed, retry", { n: failed }) : images > 0 ? tn(images, "{n} image", "{n} images") : "",
    pick: frames ? tn(frames.count, "{n} frame", "{n} frames") : t("needs frames"),
  };
  for (const name of ["edit", "pack", "compose"]) if (done.has(name)) notes[name] = t("saved");
  return notes;
}

// A step that needs a look: the last render left images that failed.
export const attentionSteps = (studio: Studio | null): Set<string> =>
  new Set((studio?.stages?.generate?.failed || 0) > 0 ? ["generate"] : []);

// The guided chain: a step the project is not ready for is not clickable. Generate needs a
// pipeline and saved prompts; the build steps are never locked: with no frame set they open a
// start page (import a folder or a video, or build from renders), so the build half works alone.
export function blockedSteps(studio: Studio | null, pipeline: string | null): Set<string> {
  const prompts = studio?.stages?.prompts?.count || 0;
  return new Set(pipeline && prompts > 0 ? [] : ["generate"]);
}

// The rail's counts. What waits in compose: frame sets the server says wait for a pick (not made
// from another set, no picks saved and nothing cut out yet; Studio._waits_for_pick). It once
// scanned the latest 50 events for a "picked" one, which counted sets made from another and sets
// picked before the window.
export function railBadges(studio: Studio | null, toReview: number): Record<string, Badge> {
  const waiting = (studio?.build?.sets || []).filter((set) => set.waits_for_pick);
  return {
    ...(waiting.length ? { edit: { count: waiting.length, title: tn(waiting.length, "{n} frame set not picked yet", "{n} frame sets not picked yet") } } : {}),
    ...(toReview > 0 ? { assets: { count: toReview, title: tn(toReview, "{n} render to review", "{n} renders to review") } } : {}),
  };
}

// Generate ends where its renders are reviewed: the assets, on what waits there.
export function reviewHandoff(toReview: number, onClick: () => void) {
  return {
    label: toReview > 0 ? tn(toReview, "review {n} in assets →", "review {n} in assets →") : t("on to assets →"),
    title: t("review the renders: keep the good ones"),
    note: toReview > 0 ? t("keep the good ones") : t("nothing waits for review"),
    onClick,
  };
}
