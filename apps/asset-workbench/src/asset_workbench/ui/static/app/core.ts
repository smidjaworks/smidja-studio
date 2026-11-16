// The shell's state in one object, as its hooks build it up (app/shell.ts): what each part of
// the shell reads, and what the actions that move between projects, places and steps change.

import type { Toaster } from "../ui/banner.js";
import type { useCatalog } from "../stages/catalog/state.js";
import type { RailState } from "./activity.js";
import type { Place, ShellAsks } from "./place.js";
import type { Projects } from "./projects.js";
import type { Pipelines, StepState } from "./stage.js";
import type { AddressRefs } from "./route_sync.js";

export type Catalog = ReturnType<typeof useCatalog>;

export type ShellCore = {
  showBanner: Toaster;
  projects: Projects;
  place: Place;
  asks: ShellAsks;
  // The window's two rails: history (the code's activity rail) and the jobs bar.
  activity: RailState;
  jobsRail: RailState;
  catalog: Catalog;
  address: AddressRefs;
  steps: StepState;
  pipelines: Pipelines;
  // The open project's id as the list has it, and as the shell uses it (a folder opened from the
  // command line is "cli").
  listedActive: string | null;
  activeId: string | null;
  // A project that has frame sets but never had prompts (one that began as a folder of frames).
  buildOnly: boolean;
  // The step each half was last on, per project, so generate and compose on the rail go back to it.
  lastStep: { current: Record<string, Record<string, string>> };
};
