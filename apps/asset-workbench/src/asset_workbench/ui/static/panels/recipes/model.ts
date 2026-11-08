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

// Where a step of a run stands: answered, the one running, parked for you, or still to come.
export function stepState(run: Run | null, step: StripStep, order: ReadonlyArray<StripStep>): StepState {
  if (!run) return "todo";
  const progress = (run.plan || null) as Progress | null;
  const done = new Set<string>(progress?.done || []);
  const loopDone = step.loop ? ((progress?.loops as Record<string, { done?: string[] }> | undefined)?.[step.loop]?.done || []) : [];
  if (done.has(step.id) || loopDone.includes(step.id) || (step.loop && done.has(step.loop))) return "done";
  const parkedAt = (progress?.parked_at || "").replace(/:after$/, "");
  if (run.state === "parked" && (parkedAt === step.id || parkedAt === step.loop)) return "parked";
  if (run.state === "stopped" || run.state === "failed") return "stopped";
  if (run.state === "running") {
    const first = order.find((s) => stepState({ ...run, state: "waiting" } as Run, s, order) !== "done");
    if (first && first.id === step.id) return "running";
  }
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
  runs.filter((run) => (run.body as { recipe?: string }).recipe === recipeId).reverse();

export const isLive = (run: Run | null): boolean => !!run && (run.state === "waiting" || run.state === "running");
