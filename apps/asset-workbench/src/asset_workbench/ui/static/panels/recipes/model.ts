import { tw, w } from "../../lib/i18n.js";

// The recipes place's model (docs/spec/sections/recipes.md): a recipe is a named plan of steps, a
// run is the plan on something, walked on the server (its progress says what each step answered
// and where it parked). The place shows one plan as a strip of steps (V2 on the recipes canvas);
// this is what it reads off a plan, a run and a step's schema, with nothing drawn.

export type Recipe = Schema<"Recipe">;
export type StepDesc = Schema<"StepDescription">;
export type Run = Schema<"RecipeRun">;
export type PlanStep = Schema<"PlanStep">;
export type Progress = Schema<"RunProgress">;

// A step as the strip shows it: its place in the plan, and the loop it is in, if one.
export type StripStep = { id: string; step: string; args: Record<string, unknown>; stop: boolean; loop: string | null };

export type StepState = "done" | "running" | "parked" | "todo" | "stopped";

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
  pick: w("pick the frames that stand out"),
  remove_bg: w("remove the background"),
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

// Whether a step of a run has answered: in the plan's done list, or its loop's (a round's), or
// the loop it is in is done.
function isDone(progress: Progress | null, step: StripStep): boolean {
  const done = progress?.done || [];
  if (done.includes(step.id)) return true;
  if (!step.loop) return false;
  const loops = (progress?.loops || {}) as Record<string, { done?: string[] }>;
  return done.includes(step.loop) || (loops[step.loop]?.done || []).includes(step.id);
}

// Where a step of a run stands: answered, the one running (the first not answered), parked
// for you, or still to come.
export function stepState(run: Run | null, step: StripStep, order: ReadonlyArray<StripStep>): StepState {
  if (!run) return "todo";
  const progress = (run.plan || null) as Progress | null;
  if (isDone(progress, step)) return "done";
  const parkedAt = (progress?.parked_at || "").replace(/:after$/, "");
  if (run.state === "parked" && (parkedAt === step.id || parkedAt === step.loop)) return "parked";
  if (run.state === "stopped" || run.state === "failed") return "stopped";
  if (run.state === "running" && order.find((s) => !isDone(progress, s))?.id === step.id) return "running";
  return "todo";
}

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

// The runs of one recipe, newest first.
export const runsOf = (runs: ReadonlyArray<Run>, recipeId: string | null): Run[] =>
  runs.filter((run) => ((run.body as { recipe?: string | null }).recipe ?? null) === recipeId).reverse();

export const isLive = (run: Run | null): boolean => !!run && (run.state === "waiting" || run.state === "running");
