// What the review stage narrows its renders by besides stars and tags (gallery_scope.tsx draws
// the controls): whether they are kept, which pipeline made them, which run and which generate
// tab; and the orders and groups the gallery shows them in. Pure: each works on the image list
// the stage already holds.

import { locale } from "../lib/i18n.js";

// What these read of a render.
export type ScopedImage = {
  id: string;
  file?: string | null;
  tab?: string | null;
  params?: { workflow?: string | null } | null;
  seed?: number | null;
  prompt?: string | null;
  prompt_index?: number | null;
  starred?: boolean | null;
};

// `busy` narrows to renders whose border is not one flat colour (they key badly in edit).
// `tab` narrows to the renders of one generate tab (null: every tab's).
export type Scope = { kept: string; pipelines: string[]; run: string | null; busy: boolean; tab: string | null };

export const NO_SCOPE: Scope = { kept: "all", pipelines: [], run: null, busy: false, tab: null };

export function isScoped(scope: Scope): boolean {
  return scope.kept !== "all" || scope.pipelines.length > 0 || scope.run !== null || !!scope.busy || !!scope.tab;
}

// The generate tab a render was made in; one from before tabs is the first tab's.
export const tabOf = (image: ScopedImage): string => image.tab || "1";

// The run folder an image was rendered into (``run-20251008-162200``), from its file path.
export function runOf(image: ScopedImage): string | null {
  const found = /(run-\d{8}-\d{6}(?:-\d+)?)/.exec(image.file || "");
  return found ? found[1] : null;
}

export function pipelineOf(image: ScopedImage): string | null {
  return (image.params && image.params.workflow) || null;
}

const NO_BUSY: ReadonlySet<string> = new Set();

// Picked pipelines (a multiple SelectBox, so a long list never runs off the bar) are alternatives (an image has one pipeline), while kept and
// run narrow further, so the three together read as "kept AND from flux OR sdxl AND this run".
export function applyScope<T extends ScopedImage>(images: T[], scope: Scope, kept: ReadonlySet<string>, busy: ReadonlySet<string> = NO_BUSY): T[] {
  return images.filter(
    (image) =>
      (scope.kept === "all" || (scope.kept === "kept") === kept.has(image.id)) &&
      (scope.pipelines.length === 0 || scope.pipelines.includes(pipelineOf(image) as string)) &&
      (scope.run === null || runOf(image) === scope.run) &&
      (!scope.busy || busy.has(image.id)) &&
      (!scope.tab || tabOf(image) === scope.tab)
  );
}

// The orders the gallery can show its renders in. "as rendered" is the order they came in.
export const SORTS: ReadonlyArray<[string, string]> = [
  ["rendered", "as rendered"],
  ["newest", "newest first"],
  ["seed", "seed"],
  ["prompt", "prompt"],
  ["starred", "starred first"],
  ["kept", "kept first"],
];

type Order = (a: ScopedImage, b: ScopedImage) => number;

// The images in the order `sort` names; ties keep the order they came in.
export function sortImages<T extends ScopedImage>(images: T[], sort: string, kept: ReadonlySet<string>): T[] {
  const at = new Map(images.map((image, index) => [image.id, index]));
  const place = (image: ScopedImage) => at.get(image.id) as number;
  const orders: Record<string, Order> = {
    newest: (a, b) => place(b) - place(a),
    seed: (a, b) => (a.seed ?? Infinity) - (b.seed ?? Infinity),
    prompt: (a, b) => (a.prompt || "").localeCompare(b.prompt || ""),
    starred: (a, b) => Number(!!b.starred) - Number(!!a.starred),
    kept: (a, b) => Number(kept.has(b.id)) - Number(kept.has(a.id)),
  };
  const order = orders[sort];
  if (!order) return images;
  return [...images].sort((a, b) => order(a, b) || place(a) - place(b));
}

// [name, count] pairs, most used first.
export function pipelinesOf(images: ReadonlyArray<ScopedImage>): Array<[string, number]> {
  const counts = new Map<string, number>();
  for (const image of images) {
    const name = pipelineOf(image);
    if (name) counts.set(name, (counts.get(name) || 0) + 1);
  }
  return [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}

export type Run = { id: string; count: number; keptCount: number; pipelines: Set<string> };

// The runs among the images, newest first: the folder names sort by time.
export function runsOf(images: ReadonlyArray<ScopedImage>, kept: ReadonlySet<string>): Run[] {
  const runs = new Map<string, Run>();
  for (const image of images) {
    const id = runOf(image);
    if (!id) continue;
    const run = runs.get(id) || { id, count: 0, keptCount: 0, pipelines: new Set<string>() };
    run.count += 1;
    run.keptCount += kept.has(image.id) ? 1 : 0;
    const pipeline = pipelineOf(image);
    if (pipeline) run.pipelines.add(pipeline);
    runs.set(id, run);
  }
  return [...runs.values()].sort((a, b) => b.id.localeCompare(a.id));
}

export type RunGroup<T> = { id: string | null; items: T[]; pipelines: Set<string> };

// The images under their runs, newest run first; images with no run folder (a file
// rendered elsewhere) come last as one group with no id. Each keeps its given order.
export function groupByRun<T extends ScopedImage>(images: ReadonlyArray<T>): RunGroup<T>[] {
  const groups = new Map<string | null, RunGroup<T>>();
  for (const image of images) {
    const id = runOf(image);
    const group = groups.get(id) || { id, items: [], pipelines: new Set<string>() };
    group.items.push(image);
    const pipeline = pipelineOf(image);
    if (pipeline) group.pipelines.add(pipeline);
    groups.set(id, group);
  }
  return [...groups.values()].sort((a, b) =>
    a.id === null ? 1 : b.id === null ? -1 : b.id.localeCompare(a.id));
}

export type PromptGroup<T> = { index: number | null; prompt: string | null | undefined; items: T[]; earlier: T[] };

// The images under the prompt that made them, by prompt number. A prompt edited since
// some were rendered keeps those apart as its "earlier" take: `items` are the ones made
// from its newest words, `earlier` the rest. Images with no prompt number come last.
export function groupByPrompt<T extends ScopedImage>(images: ReadonlyArray<T>): PromptGroup<T>[] {
  const groups = new Map<number | null, { index: number | null; all: T[] }>();
  for (const image of images) {
    const key = image.prompt_index ?? null;
    const group = groups.get(key) || { index: key, all: [] };
    group.all.push(image);
    groups.set(key, group);
  }
  return [...groups.values()]
    .sort((a, b) => (a.index === null ? 1 : b.index === null ? -1 : a.index - b.index))
    .map(({ index, all }) => {
      const latest = all[all.length - 1].prompt;
      return {
        index,
        prompt: latest,
        items: all.filter((image) => image.prompt === latest),
        earlier: all.filter((image) => image.prompt !== latest),
      };
    });
}

// `seconds` tells apart runs started in the same minute.
export function runLabel(id: string | null | undefined, seconds = false): string {
  const match = /^run-(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})?(?:-(\d+))?/.exec(id || "");
  if (!match) return id || "";
  const when = new Date(+match[1], +match[2] - 1, +match[3], +match[4], +match[5], +(match[6] || 0));
  const text = when.toLocaleString(locale, {
    month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", ...(seconds ? { second: "2-digit" } : {}),
  });
  return seconds && match[7] ? `${text} (${match[7]})` : text;
}

// Each run's label, with the seconds only where two would otherwise read the same.
export function runLabels(runs: ReadonlyArray<{ id: string }>): string[] {
  const plain = runs.map((run) => runLabel(run.id));
  return runs.map((run, index) => (plain.indexOf(plain[index]) !== plain.lastIndexOf(plain[index]) ? runLabel(run.id, true) : plain[index]));
}

export const KEPT: ReadonlyArray<[string, string]> = [
  ["all", "all"],
  ["kept", "kept"],
  ["not", "not kept"],
];
