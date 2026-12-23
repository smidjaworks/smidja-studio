// How the activity rail (activity.tsx) draws each kind of event: its glyph, its one-line label,
// its chips, and the stage a click returns to. Every kind workbench-events records has an entry
// here (tests/core/test_events.py reads SHAPES); the counts and the filter are worked out here too.

import type { ComponentType } from "preact";
import { DAY_MS, bytesText, dayText } from "../../lib/format.js";
import { t, tn, w } from "../../lib/i18n.js";
import {
  IconCheck, IconClock, IconDownload, IconExpand, IconFilm, IconFolder, IconImage, IconLibrary, IconPencil, IconRepeat, IconTrash,
} from "../../ui/icons.js";
import type { IconProps } from "../../ui/icons.js";

export type ActivityEvent = Schema<"Event">;
// The kinds the rail draws; an event of a kind it does not know (UnknownEvent) is a clock and its name.
type Kind = "prompts" | "described" | "rendered" | "kept" | "imported" | "deleted" | "built" | "removed" | "pruned"
  | "likeness" | "grouped" | "picked" | "cutout" | "packed" | "animated" | "composed" | "recipe";
type EventOf<K extends Kind> = Extract<ActivityEvent, { kind: K }>;

export type Shape = {
  icon: ComponentType<IconProps>;
  tint?: string;
  label: string;
  chips: string[];
  quote?: string;
  stage: string | null;
  open?: string;
};

const named = (...names: unknown[]): string[] => names.filter((name): name is string => !!name && typeof name === "string");

// A likeness check's line: how many of those checked looked odd, or that they all look alike.
function likenessLine(isRenders: boolean, odd: number, checked: number): string {
  if (isRenders) return odd ? t("{odd} of {n} renders looked odd", { odd, n: checked }) : t("{n} renders look alike", { n: checked });
  return odd ? t("{odd} of {n} frames looked odd", { odd, n: checked }) : t("{n} frames look alike", { n: checked });
}

// A recipe run's line, by where it got to.
const RECIPE_LINES: Record<string, () => string> = {
  started: () => t("started a recipe"),
  parked: () => t("a recipe waits for you"),
  done: () => t("a recipe ran"),
  stopped: () => t("a recipe was stopped"),
  failed: () => t("a recipe failed"),
};

// Each event kind decides its glyph, its one-line label, its chips, and the stage
// a click returns to. The green tick is the shared "kept" mark.
const SHAPES: { [K in Kind]: (e: EventOf<K>) => Shape } = {
  prompts: (e) => ({
    icon: IconPencil,
    label: tn(e.count ?? 0, "wrote {n} prompt", "wrote {n} prompts"),
    chips: named(e.target),
    quote: e.snippet || "",
    stage: "prompts",
    open: t("open prompts →"),
  }),
  described: (e) => ({
    icon: IconImage,
    label: tn(e.count ?? 0, "read {n} thing off a picture", "read {n} things off a picture"),
    chips: named(e.workflow),
    quote: e.snippet || "",
    stage: "prompts",
    open: t("open prompts →"),
  }),
  rendered: (e) => ({
    icon: IconImage,
    label: t("rendered {n}", { n: e.count }),
    chips: named(e.seed != null ? t("seed {seed}", { seed: e.seed }) : null, e.workflow),
    stage: "generate",
    open: Array.isArray(e.image_ids) ? t("open images →") : "",
  }),
  kept: (e) => ({
    icon: IconCheck,
    tint: "ok",
    label: t("kept {n} · saved", { n: e.count }),
    chips: [t("to assets")],
    stage: "assets",
    open: t("open assets →"),
  }),
  imported: (e) => ({
    icon: IconDownload,
    tint: "ok",
    label: tn(e.count ?? 0, "imported {n} file · kept", "imported {n} files · kept"),
    chips: [t("from disk")],
    stage: "assets",
    open: t("open assets →"),
  }),
  deleted: (e) => ({
    icon: IconTrash,
    label: tn(e.count ?? 0, "deleted {n} render", "deleted {n} renders"),
    chips: [],
    stage: null,
  }),
  recipe: (e) => ({
    icon: IconRepeat,
    label: (RECIPE_LINES[e.state ?? ""] ?? RECIPE_LINES.started)(),
    chips: named(e.name),
    stage: "recipes",
    open: t("open recipes →"),
  }),
  // The build half: each save names its frame set and jumps to its own step.
  built: (e) => ({
    icon: IconFolder,
    tint: "build",
    label: e.mode === "version" ? t("saved a version of {n}", { n: e.count }) : t("built a set of {n}", { n: e.count }),
    chips: named(e.set, tn(e.count ?? 0, "from {n} render", "from {n} renders")),
    stage: "pick",
    open: t("open pick →"),
  }),
  removed: (e) => ({
    icon: IconTrash,
    tint: "build",
    label: t("removed a set of {n}", { n: e.frames }),
    chips: named(e.set),
    stage: null,
  }),
  pruned: (e) => ({
    icon: IconTrash,
    label: t("pruned {size}", { size: bytesText(e.freed || 0) }),
    chips: Object.keys(e.rules || {}),
    stage: null,
  }),
  // A frame set's frames on pick, or held renders in the build hand-off sheet.
  likeness: (e) => {
    const isRenders = e.scope === "renders";
    return {
      icon: IconImage,
      tint: isRenders ? undefined : "build",
      label: likenessLine(isRenders, e.odd ?? 0, e.checked ?? 0),
      chips: named(e.set, e.workflow),
      stage: isRenders ? "assets" : "pick",
      open: isRenders ? t("open assets →") : t("open pick →"),
    };
  },
  grouped: (e) => ({
    icon: IconImage,
    label: tn(e.groups ?? 0, "grouped {count} renders into {n} look", "grouped {count} renders into {n} looks", { count: e.count }),
    chips: named(e.workflow),
    stage: "assets",
    open: t("open assets →"),
  }),
  picked: (e) => ({
    icon: IconCheck,
    tint: "build",
    label: tn(e.count ?? 0, "picked {n} frame", "picked {n} frames"),
    chips: named(e.set),
    stage: "pick",
    open: t("open pick →"),
  }),
  cutout: (e) => ({
    icon: IconExpand,
    tint: "build",
    label: tn(e.count ?? 0, "cut out {n} frame", "cut out {n} frames"),
    chips: named(e.set),
    stage: "edit",
    open: t("open edit →"),
  }),
  packed: (e) => ({
    icon: IconLibrary,
    tint: "build",
    label: e.name ? t("packed {name}", { name: e.name }) : t("packed a sheet"),
    chips: named(e.set),
    stage: "pack",
    open: t("open the sheet →"),
  }),
  animated: (e) => ({
    icon: IconFilm,
    tint: "build",
    label: e.name ? t("animated {name}", { name: e.name }) : t("animated an animation"),
    chips: named(e.set),
    stage: "animate",
    open: t("open the animations →"),
  }),
  composed: (e) => ({
    icon: IconFilm,
    tint: "build",
    label: e.name ? t("composed {name}", { name: e.name }) : t("composed an animation"),
    chips: named(e.set),
    stage: "compose",
    open: t("open the scene →"),
  }),
};

// The build half's kinds, which the "build" filter groups.
const BUILD_KINDS: ReadonlyArray<string> = ["built", "removed", "picked", "cutout", "packed", "animated", "composed"];
export const inFilter = (event: ActivityEvent, filter: string): boolean =>
  filter === "all" || (filter === "build" ? BUILD_KINDS.includes(event.kind) : event.kind === filter);

export function shapeOf(event: ActivityEvent): Shape {
  const kind = event.kind;
  if (!(kind in SHAPES)) return { icon: IconClock, label: event.kind, chips: [], stage: null };
  // The kind is one SHAPES draws, so the event is that kind's.
  const draw = SHAPES[kind as Kind] as (e: ActivityEvent) => Shape;
  return draw(event);
}

// The rail's filters; each label is a marked word, drawn with tw().
export const FILTERS = [
  { id: "all", label: w("all") },
  { id: "prompts", label: w("prompts") },
  { id: "rendered", label: w("renders") },
  { id: "build", label: w("build") },
  { id: "kept", label: w("kept") },
];

export type Counts = Record<string, number>;

// How many of each filter's events there are.
export function countsOf(events: ActivityEvent[]): Counts {
  const tally: Counts = { all: events.length, prompts: 0, rendered: 0, build: 0, kept: 0 };
  for (const event of events) {
    if (BUILD_KINDS.includes(event.kind)) tally.build += 1;
    else if (event.kind in tally) tally[event.kind] += 1;
  }
  return tally;
}

// Which day an event belongs to, for the group headings.
function dayOf(iso: string): string {
  const then = new Date(iso);
  if (Number.isNaN(then.getTime())) return t("earlier");
  const midnight = (date: Date): number => new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
  const days = Math.round((midnight(new Date()) - midnight(then)) / DAY_MS);
  if (days <= 0) return t("today");
  if (days === 1) return t("yesterday");
  return dayText(then);
}

export type DayGroup = { day: string; events: ActivityEvent[] };

// Events arrive newest first, so a group heading is just where the day changes.
export function groupsByDay(shown: ActivityEvent[]): DayGroup[] {
  const groups: DayGroup[] = [];
  for (const event of shown) {
    const day = dayOf(event.at as string); // every event carries when it happened, the unknown kinds too
    if (!groups.length || groups[groups.length - 1].day !== day) groups.push({ day, events: [] });
    groups[groups.length - 1].events.push(event);
  }
  return groups;
}
