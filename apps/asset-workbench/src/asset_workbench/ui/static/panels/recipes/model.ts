import { t, tw, w } from "../../lib/i18n.js";
import { timeText } from "../../lib/format.js";
import { isLive } from "../../shared/recipe_runs.js";

// The recipes place's model (docs/spec/sections/recipes.md): a recipe is a named plan of steps, a
// run is the plan on something, walked on the server (its progress says what each step answered
// and where it parked). The place shows one plan as a strip of steps (V2 on the recipes canvas);
// this is what it reads off a plan, a run and a step's schema, with nothing drawn.

export type Recipe = Schema<"Recipe">;
export type StepDesc = Schema<"StepDescription">;
export type Run = Schema<"RecipeRun">;
export type PlanStep = Schema<"PlanStep">;
type Progress = Schema<"RunProgress">;

// What a run (or a plan) is made on: a board, a group of it, or a render (a kept clip, for "then…").
export type RunTarget = { board: string | null; group: string | null; render?: string | null };

// A step's changed args, and those of every step by its id: the next run's knobs.
export type StepKnobs = Record<string, unknown>;
export type Knobs = Record<string, StepKnobs>;

// A step as the strip shows it: its place in the plan, and the loop it is in, if one.
export type StripStep = { id: string; step: string; args: Record<string, unknown>; stop: boolean; loop: string | null };

type StepState = "done" | "running" | "interrupted" | "parked" | "todo" | "stopped" | "failed";

type Link = { from: string | string[] };

// An arg taken from an earlier step's answer ({"from": "s1"}), not typed by hand.
export const isLink = (value: unknown): value is Link =>
  !!value && typeof value === "object" && Object.keys(value as object).join() === "from";

// The plan's steps in order, a loop's own where the loop is; a loop itself is no row.
export function stripSteps(steps: ReadonlyArray<PlanStep>): StripStep[] {
  const out: StripStep[] = [];
  for (const spec of steps) {
    const loop = spec.loop as { steps?: PlanStep[] } | undefined;
    if (loop) {
      for (const inner of loop.steps || []) out.push(row(inner, spec.id));
    } else {
      out.push(row(spec, null));
    }
  }
  return out;
}

// A step's changed args but the ones left empty: those are none, and the step's own value runs.
const filledKnobs = (knobs: StepKnobs | undefined): StepKnobs =>
  Object.fromEntries(Object.entries(knobs || {}).filter(([, value]) => value !== ""));

// The plan as the place shows it: the changed args and the stops asked for folded into its steps, a
// loop's own among them. What a draft is run, saved and planned on from.
export function planAsShown(steps: ReadonlyArray<PlanStep>, knobs: Knobs, stops: Record<string, boolean>): PlanStep[] {
  return steps.map((spec) => {
    const loop = spec.loop as { steps?: PlanStep[] } | undefined;
    if (loop) return { ...spec, loop: { ...loop, steps: planAsShown(loop.steps || [], knobs, stops) } };
    const shown = { ...spec, args: { ...(spec.args || {}), ...filledKnobs(knobs[spec.id]) } };
    return spec.id in stops ? { ...shown, stop: stops[spec.id] } : shown;
  });
}

// The knobs for a run of a recipe: each step's changed args, with a stop asked for folded in as `stop`.
export function runKnobs(knobs: Knobs, stops: Record<string, boolean>): Knobs {
  const out: Knobs = Object.fromEntries(Object.entries(knobs).map(([id, args]) => [id, filledKnobs(args)]));
  for (const [id, stop] of Object.entries(stops)) out[id] = { ...(out[id] || {}), stop };
  return out;
}

const row = (spec: PlanStep, loop: string | null): StripStep =>
  ({ id: spec.id, step: spec.step || "", args: (spec.args || {}) as Record<string, unknown>, stop: !!spec.stop, loop });

// The steps' names as the page says them (the server's labels are English; a step the page
// does not know keeps the server's).
const STEP_WORDS: Record<string, string> = {
  read_board: w("read the board"),
  describe: w("describe the pictures"),
  write_prompts: w("write prompts"),
  render: w("render"),
  keep: w("you keep what fits"),
  extract: w("extract the frames"),
  one_frame: w("a frame set of the picture"),
  sequence: w("put the frames in order"),
  pick: w("pick the frames that stand out"),
  remove_bg: w("remove the background"),
  clean: w("clean the stray pixels"),
  shadow: w("take a shadow out"),
  place: w("cut each frame at its place"),
  size: w("one size, feet on one line"),
  cell: w("one box, one exact size"),
  warp: w("put it in perspective"),
  pack: w("pack the sheet"),
  animate: w("make an animation"),
  assign: w("into the catalog"),
  "refine.start": w("start from the prompt"),
  "refine.render": w("render"),
  "refine.describe": w("describe the picture"),
  "refine.improve": w("improve the prompt"),
  "refine.settle": w("finish the loop"),
};

export const stepLabel = (desc: StepDesc | undefined, stepId: string): string =>
  STEP_WORDS[stepId] ? tw(STEP_WORDS[stepId]) : desc?.label || stepId;

// A step's inputs and what it gives, as the page says them (the schemas' names are code); one
// the page does not know reads as its name with spaces, and `fps` stays as it is.
const ARG_WORDS: Record<string, string> = {
  workflow: w("describe pipeline"),
  kind: w("kind"),
  count: w("count"),
  rules: w("rules"),
  pipeline: w("pipeline"),
  per: w("per prompt"),
  name: w("name"),
  max_frames: w("frames at most"),
  start: w("start"),
  end: w("end"),
  way: w("how to pick"),
  loop: w("loop"),
  frames: w("frames in order"),
  everywhere: w("gaps inside too"),
  enclosed: w("gaps inside too"),
  tolerance: w("tolerance"),
  color: w("colour"),
  one_color: w("one colour for all frames"),
  every: w("read every n pixels"),
  background: w("background"),
  speck_size: w("speck size"),
  hole_size: w("hole size"),
  leftover_size: w("leftover size"),
  size: w("box size"),
  at: w("places"),
  crop: w("crop"),
  room: w("room"),
  after: w("after the cut"),
  to: w("size"),
  width: w("width"),
  resample: w("resample"),
  columns: w("columns"),
  floor: w("tiles on the floor"),
  wall: w("on the wall"),
  wide: w("tiles wide"),
  corners: w("four corners"),
  tile: w("size of a tile"),
  leftover: w("background left on the edge"),
  height: w("height"),
  anchor: w("anchor"),
  keep: w("keep"),
  method: w("method"),
  mode: w("mode"),
  padding: w("padding"),
  trim: w("trim"),
  format: w("format"),
  reading: w("reading"),
  notes: w("notes"),
  prompts: w("prompts"),
  renders: w("renders"),
  kept: w("kept"),
  frameset: w("frame set"),
  sheet: w("sheet"),
  animation: w("animation"),
  catalog: w("catalog"),
};

export const argLabel = (name: string): string => (ARG_WORDS[name] ? tw(ARG_WORDS[name]) : name.replace(/_/g, " "));

// The steps of the plan a run walks.
export const stepsOf = (run: Run): PlanStep[] => (run.body as { steps?: PlanStep[] }).steps || [];

// The step a run is parked at, by its id: one that stops *after* it answered is said as "s1:after".
export const stepAt = (at: string | null | undefined): string => (at || "").replace(/:after$/, "");

// Whether a step of a run has answered: in the plan's done list, or its loop's (a round's), or
// the loop it is in is done.
function isDone(progress: Progress | null, step: StripStep): boolean {
  const done = progress?.done || [];
  if (done.includes(step.id)) return true;
  if (!step.loop) return false;
  const loops = (progress?.loops || {}) as Record<string, { done?: string[] }>;
  return done.includes(step.loop) || (loops[step.loop]?.done || []).includes(step.id);
}

// The states of a run that say themselves at the step it is on, or ended at.
const AT_STEP: ReadonlyArray<string> = ["running", "interrupted", "stopped", "failed"];

// Where a step of a run stands: answered, the one running (the first not answered) or the one the
// run was cut off at, parked for you, the one it failed or was stopped at, or still to come (as
// are the steps after the one a run ended at: it never got to them).
export function stepState(run: Run | null, step: StripStep, order: ReadonlyArray<StripStep>): StepState {
  if (!run) return "todo";
  const progress = (run.plan || null) as Progress | null;
  if (isDone(progress, step)) return "done";
  const parkedAt = stepAt(progress?.parked_at);
  if (isWaiting(run) && (parkedAt === step.id || parkedAt === step.loop)) return "parked";
  if (AT_STEP.includes(run.state) && order.find((s) => !isDone(progress, s))?.id === step.id) return run.state as StepState;
  return "todo";
}

// The step a run ended at without finishing: where it failed, or was stopped.
export const isEndedAt = (state: StepState): boolean => state === "failed" || state === "stopped";

// What a step answered in a run, if it has.
export const answerOf = (run: Run | null, id: string): Record<string, unknown> | null =>
  ((run?.plan as Progress | null)?.answers?.[id] as Record<string, unknown> | undefined) ?? null;

// One field of a step's form, read off its schema's properties; an arg a link fills is no field.
export type Field = {
  name: string;
  type: "string" | "integer" | "number" | "boolean" | "enum";
  options?: string[];
  min?: number;
  max?: number;
  fallback?: unknown;
  description?: string;
};

type Property = { type?: string | string[]; enum?: string[]; minimum?: number; maximum?: number; default?: unknown; description?: string };

export function fieldsOf(desc: StepDesc | undefined, args: Record<string, unknown>): Field[] {
  const properties = (desc?.schema?.properties || {}) as Record<string, Property>;
  return Object.entries(properties)
    .filter(([name, property]) => name !== "on" && !isLink(args[name]) && !(property.type === "object"))
    .map(([name, property]) => fieldOf(name, property));
}

function fieldOf(name: string, property: Property): Field {
  const types = Array.isArray(property.type) ? property.type : [property.type || "string"];
  const type = property.enum ? "enum" : types.includes("integer") ? "integer" : types.includes("number") ? "number" : types.includes("boolean") ? "boolean" : "string";
  return { name, type, options: property.enum, min: property.minimum, max: property.maximum, fallback: property.default, description: property.description };
}

// The recipe a run was made from; null for a plan run as it was.
export const recipeOf = (run: Run): string | null => (run.body as { recipe?: string | null }).recipe ?? null;

// The runs of one recipe, newest first.
export const runsOf = (runs: ReadonlyArray<Run>, recipeId: string | null): Run[] =>
  runs.filter((run) => recipeOf(run) === recipeId).reverse();

// A run still on its way (shared/recipe_runs.ts says it, for assets' band too).
export { isLive };

const RUN_STATE: Record<string, () => string> = {
  waiting: () => t("waiting its turn"),
  running: () => t("running"),
  parked: () => t("waits for you"),
  interrupted: () => t("cut off"),
  done: () => t("done"),
  failed: () => t("failed"),
  stopped: () => t("stopped"),
};

// A run's state in words; one the page does not know yet says itself.
export const stateText = (state: string): string => (RUN_STATE[state] ? RUN_STATE[state]() : state);

// A run that waits for you (parked at a step).
export const isWaiting = (run: Run): boolean => run.state === "parked";

// A run that is over, however it went: neither on its way nor waiting for you.
export const isEnded = (run: Run): boolean => !isLive(run) && !isWaiting(run);

// When a run started (or was asked for, while it waits its turn), as the clock shows it.
export const startedText = (run: Run): string => timeText(run.started_at ?? run.asked_at);

// A run something else owns (a refine loop's): that place shows it, and stops it.
export const isOwned = (run: Run): boolean => !!(run.body as { owner?: string | null }).owner;

// The step a run is on, among its steps' states: running, cut off there, or waiting for you.
export const isAt = (state: StepState): boolean => state === "running" || state === "interrupted" || state === "parked";

// A run cut off (by a restart, or by ComfyUI not answering): it goes on from the step it was on
// once the line is resumed.
export const isCutOff = (run: Run): boolean => run.state === "interrupted";

// A run that ended without finishing and can be run again: a new run of its plan. An owned one is
// run again where it was started.
export const canRunAgain = (run: Run): boolean =>
  (run.state === "failed" || run.state === "stopped") && !isOwned(run);

// What a run again is asked with: the run's own name, plan and recipe.
export function planOf(run: Run): { name: string; steps: PlanStep[]; recipe: string | null } {
  return { name: run.label, steps: stepsOf(run), recipe: recipeOf(run) };
}

// How far a run is: its steps answered of all, and the step it is on (running, cut off, or waiting for you).
export function progressOf(run: Run): { done: number; total: number; at: StripStep | null } {
  const steps = stripSteps(stepsOf(run));
  const states = steps.map((step) => stepState(run, step, steps));
  const at = steps[states.findIndex(isAt)] ?? null;
  return { done: states.filter((state) => state === "done").length, total: steps.length, at };
}

// A run's number among its recipe's runs, oldest first ("run 2").
export const runNumber = (runs: ReadonlyArray<Run>, run: Run): number =>
  runs.filter((r) => recipeOf(r) === recipeOf(run)).findIndex((r) => r.id === run.id) + 1;
