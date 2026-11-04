// How the activity rail (activity.tsx) draws each kind of event: its glyph, its one-line label,
// its chips, and the stage a click returns to. Every kind workbench-events records has an entry
// here (tests/core/test_events.py reads SHAPES); the counts and the filter are worked out here too.

import type { ComponentType } from "preact";
import { bytesText, dayText, plural } from "../../lib/format.js";
import {
  IconCheck, IconClock, IconExpand, IconFilm, IconFolder, IconImage, IconLibrary, IconPencil, IconTrash,
} from "../../ui/icons.js";
import type { IconProps } from "../../ui/icons.js";

export type ActivityEvent = Schema<"Event">;
// The kinds the rail draws; an event of a kind it does not know (UnknownEvent) is a clock and its name.
type Kind = "prompts" | "described" | "rendered" | "kept" | "deleted" | "built" | "removed" | "pruned"
  | "likeness" | "grouped" | "picked" | "cutout" | "packed" | "animated" | "composed";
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

// Each event kind decides its glyph, its one-line label, its chips, and the stage
// a click returns to. The green tick is the shared "kept" mark.
const SHAPES: { [K in Kind]: (e: EventOf<K>) => Shape } = {
  prompts: (e) => ({
    icon: IconPencil,
    label: `wrote ${plural(e.count ?? 0, "prompt")}`,
    chips: named(e.target),
    quote: e.snippet || "",
    stage: "prompts",
    open: "open prompts",
  }),
  described: (e) => ({
    icon: IconImage,
    label: `read ${plural(e.count ?? 0, "thing")} off a picture`,
    chips: named(e.workflow),
    quote: e.snippet || "",
    stage: "prompts",
    open: "open prompts",
  }),
  rendered: (e) => ({
    icon: IconImage,
    label: `rendered ${e.count}`,
    chips: named(e.seed != null ? `seed ${e.seed}` : null, e.workflow),
    stage: "generate",
    open: Array.isArray(e.image_ids) ? "open images" : "",
  }),
  kept: (e) => ({
    icon: IconCheck,
    tint: "ok",
    label: `kept ${e.count} · saved`,
    chips: ["to assets"],
    stage: "assets",
    open: "open assets",
  }),
  deleted: (e) => ({
    icon: IconTrash,
    label: `deleted ${plural(e.count ?? 0, "render")}`,
    chips: [],
    stage: null,
  }),
  // The build half: each save names its frame set and jumps to its own step.
  built: (e) => ({
    icon: IconFolder,
    tint: "build",
    label: `built a set of ${e.count}`,
    chips: named(e.set, `from ${plural(e.count ?? 0, "render")}`),
    stage: "pick",
    open: "open pick",
  }),
  removed: (e) => ({
    icon: IconTrash,
    tint: "build",
    label: `removed a set of ${e.frames}`,
    chips: named(e.set),
    stage: null,
  }),
  pruned: (e) => ({
    icon: IconTrash,
    label: `pruned ${bytesText(e.freed || 0)}`,
    chips: Object.keys(e.rules || {}),
    stage: null,
  }),
  // A frame set's frames on pick, or held renders in the build hand-off sheet.
  likeness: (e) => {
    const what = e.scope === "renders" ? "renders" : "frames";
    return {
      icon: IconImage,
      tint: e.scope === "renders" ? undefined : "build",
      label: e.odd ? `${e.odd} of ${e.checked} ${what} looked odd` : `${e.checked} ${what} look alike`,
      chips: named(e.set, e.workflow),
      stage: e.scope === "renders" ? "assets" : "pick",
      open: e.scope === "renders" ? "open assets" : "open pick",
    };
  },
  grouped: (e) => ({
    icon: IconImage,
    label: `grouped ${e.count} renders into ${plural(e.groups ?? 0, "look")}`,
    chips: named(e.workflow),
    stage: "assets",
    open: "open assets",
  }),
  picked: (e) => ({
    icon: IconCheck,
    tint: "build",
    label: `picked ${plural(e.count ?? 0, "frame")}`,
    chips: named(e.set),
    stage: "pick",
    open: "open pick",
  }),
  cutout: (e) => ({
    icon: IconExpand,
    tint: "build",
    label: `cut out ${plural(e.count ?? 0, "frame")}`,
    chips: named(e.set),
    stage: "edit",
    open: "open edit",
  }),
  packed: (e) => ({
    icon: IconLibrary,
    tint: "build",
    label: `packed ${e.name || "a sheet"}`,
    chips: named(e.set),
    stage: "pack",
    open: "open the sheet",
  }),
  animated: (e) => ({
    icon: IconFilm,
    tint: "build",
    label: `animated ${e.name || "an animation"}`,
    chips: named(e.set),
    stage: "animate",
    open: "open the animations",
  }),
  composed: (e) => ({
    icon: IconFilm,
    tint: "build",
    label: `composed ${e.name || "an animation"}`,
    chips: named(e.set),
    stage: "compose",
    open: "open the scene",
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

export const FILTERS = [
  { id: "all", label: "all" },
  { id: "prompts", label: "prompts" },
  { id: "rendered", label: "renders" },
  { id: "build", label: "build" },
  { id: "kept", label: "kept" },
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
  if (Number.isNaN(then.getTime())) return "earlier";
  const midnight = (date: Date): number => new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
  const days = Math.round((midnight(new Date()) - midnight(then)) / 86400000);
  if (days <= 0) return "today";
  if (days === 1) return "yesterday";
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
