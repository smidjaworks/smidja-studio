// The chain's steps and the rail's places that hold them, and where a project resumes.
//
// Each "half" is a place of the rail (build places rethink canvas 2026-11-17): make is
// *generate* (prompts to renders, a stepper), and the frames have three places of their own,
// sprite-workbench's pages: *edit* (pick and edit a set; every save a version), *sheet* (pack
// and its animations) and *layers* (sets laid over each other). A step's id is what the server
// and the stages call it; its name is what the address says (the generate step reads "render"
// and the compose step "scene"). A build step's `event` is the activity event that says it has
// been saved for a frame set. What each make step draws is `makeViews` in app/step_views.tsx; the
// build steps are one BuildStage.

import { navItems } from "../lib/route.js";
import { w } from "../lib/i18n.js";
import type { GuidePlace } from "../lib/guide_link.js";

export type Half = "make" | "edit" | "sheet" | "layers";
// `guide` is the guide's page on the step, and its section where the page tells of more than it:
// what the place's "?" and F1 open while the step is shown (canvas 2026-11-17, T2).
export type Step = { id: string; name: string; half: Half; event?: string; guide: GuidePlace };

export const STEPS: ReadonlyArray<Step> = [
  { id: "pipeline", name: w("pipeline"), half: "make", guide: { page: "app-generate", anchor: "pipeline-step" } },
  { id: "prompts", name: w("prompts"), half: "make", guide: { page: "app-prompts" } },
  { id: "generate", name: w("render"), half: "make", guide: { page: "app-generate", anchor: "render-step" } },
  { id: "pick", name: w("pick"), half: "edit", event: "picked", guide: { page: "app-pick" } },
  { id: "edit", name: w("edit"), half: "edit", event: "cutout", guide: { page: "app-edit" } },
  // The sheet step packs the frames and names the animations the sheet carries.
  { id: "pack", name: w("sheet"), half: "sheet", event: "packed", guide: { page: "app-pack" } },
  { id: "compose", name: w("scene"), half: "layers", event: "composed", guide: { page: "app-compose" } },
];
export const MAKE_STEPS = STEPS.filter((step) => step.half === "make");
export const BUILD_STEPS = STEPS.filter((step) => step.half !== "make");
// The step a frames place opens on when it has none of its own yet.
const FIRST_STEP: Record<string, string> = { edit: "edit", sheet: "pack", layers: "compose" };
export const firstStepOf = (half: string): string => FIRST_STEP[half] ?? "edit";
// Whether a half is one of the frames' places (not make's stepper).
export const isBuildHalf = (half: string | null | undefined): boolean => !!half && half !== "make";
// "animate" was a step of its own; asked for, it opens the sheet step on its animations.
export const STEP_NAMES = [...STEPS.map((step) => step.id), "animate"];
export const BUILD_NAMES = BUILD_STEPS.map((step) => step.id);
// A folder opened from the command line has no projects.json entry.
export const CLI_ID = "cli";

export const halfOf = (id: string | null): string | null =>
  (id === "animate" ? "sheet" : STEPS.find((step) => step.id === id)?.half ?? null);

// The rail's place for each half, and back (nav.json's `half`). Read from the rail's items as
// they are asked, after the features are known (lib/flags.ts).
export function halfOfPlace(id: string): string | undefined {
  return navItems().find((item) => item.half && item.id === id)?.half;
}

// The last item of a half wins, as an object built from the list would have it.
export function placeOfHalf(half: string): string | undefined {
  return navItems().filter((item) => item.half === half).pop()?.id;
}

// The rail's place for what is shown: a project's step is its half's place, any other its own.
export const railPlaceOf = (place: string, stage: string | null): string | undefined =>
  (place === "projects" ? placeOfHalf(halfOf(stage) ?? "make") : place);

// Where a frame set opens when no step is asked for: the step after the furthest one saved for it
// (its activity events say which). A packed set opens on its sheet, where its animations are made;
// only a set whose scene was saved opens on the scene.
export function resumeBuildStep(events: ReadonlyArray<{ kind: string; set?: string | null }>, set: string): string {
  const saved = (step: Step): boolean => events.some((event) => event.kind === step.event && event.set === set);
  const furthest = BUILD_STEPS.reduce((last, step, at) => (saved(step) ? at : last), -1);
  const sheet = BUILD_STEPS.findIndex((step) => step.id === "pack");
  return BUILD_STEPS[furthest > sheet ? furthest : Math.min(furthest + 1, sheet)].id;
}

type ResumeFrom = { studio: Answer<"getProjectState"> | null; pipeline: string | null; buildOnly: boolean };

// Where a project that was set up before should open: the first step it has not finished.
export function resumeStage({ studio, pipeline, buildOnly }: ResumeFrom): string {
  const stages = studio?.stages;
  if (buildOnly) return "pick";
  if ((stages?.generate?.count || 0) > 0) return "generate";
  if (pipeline && (stages?.prompts?.count || 0) > 0) return "generate";
  return pipeline ? "prompts" : "pipeline";
}
