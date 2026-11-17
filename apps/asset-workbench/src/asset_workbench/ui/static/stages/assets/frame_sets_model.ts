// What the frame sets place (frame_sets.tsx) lists, worked out from the server's overview: every
// set of the sources shown, in the chosen order, then narrowed by the words and the filter.
// Pure, so the place's hook only gathers.

import { bytesText } from "../../lib/format.js";
import { tn, w } from "../../lib/i18n.js";

type Overview = Schema<"FrameSetsOverview">;
export type FrameSource = Overview["projects"][number];
// A set as the place shows it: the server's, with its source's label and folder, and whether
// another set was made from it.
export type ListedSet = Schema<"SizedFrameSet"> & { project: string; project_path: string; parent_of: boolean };
// What removing a set reads of it, and what the remove sheet is given for each.
export type RemovableSet = Pick<ListedSet, "name" | "external" | "project_path">;
export type SetToRemove = { name: string; project: string };

// `label` is a marked word, drawn with tw().
type SetFilter = { id: string; label: string; test?: (set: ListedSet) => boolean };
type SetSort = { id: string; label: string; by: (a: ListedSet, b: ListedSet) => number };

export const FILTERS: SetFilter[] = [
  { id: "all", label: w("all") },
  { id: "derived", label: w("made from another"), test: (set) => !!set.from },
  { id: "unused", label: w("unused"), test: (set) => set.used_by.length === 0 && !set.parent_of },
];

export const SORTS: SetSort[] = [
  { id: "newest", label: w("newest first"), by: (a, b) => (b.updated || "").localeCompare(a.updated || "") },
  { id: "largest", label: w("largest first"), by: (a, b) => (b.bytes || 0) - (a.bytes || 0) },
  { id: "name", label: w("name"), by: (a, b) => a.name.localeCompare(b.name) || a.project.localeCompare(b.project) },
];

export const keyOf = (set: ListedSet): string => `${set.path}\n${set.name}`;
export const sizeLine = (set: ListedSet): string => `${tn(set.count, "{n} frame", "{n} frames")}${set.bytes != null ? ` · ${bytesText(set.bytes)}` : ""}`;
// The sets of a list the remove sheet can take: not a folder opened as it is.
export const removable = (list: RemovableSet[]): SetToRemove[] =>
  list.filter((set) => !set.external).map((set) => ({ name: set.name, project: set.project_path }));

// Every set of the sources shown (one, when narrowed), in the order chosen.
export function listedSets(projects: FrameSource[], narrowed: FrameSource | null, sort: string): ListedSet[] {
  const order = (SORTS.find((each) => each.id === sort) || SORTS[0]).by;
  return projects
    .filter((source) => !narrowed || source === narrowed)
    .flatMap((source) => source.sets.map((set) => ({
      ...set, project: source.label, project_path: source.path, parent_of: source.sets.some((other) => other.from === set.name),
    })))
    .sort(order);
}

// The sets whose name, source or origin hold every word typed.
export function matchingSets(all: ListedSet[], query: string): ListedSet[] {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  return all.filter((set) => words.every((word) => `${set.name} ${set.project} ${set.from || ""}`.toLowerCase().includes(word)));
}

export const filterTest = (filter: string): ((set: ListedSet) => boolean) =>
  FILTERS.find((each) => each.id === filter)?.test || (() => true);

export const countOf = (matched: ListedSet[], filter: SetFilter): number =>
  filter.test ? matched.filter(filter.test).length : matched.length;

// The head's count: sets, the room they take, and sources when several are shown.
export function countLine(all: ListedSet[], projects: FrameSource[], narrowed: FrameSource | null): string {
  const bytes = all.reduce((sum, set) => sum + (set.bytes || 0), 0);
  return `${tn(all.length, "{n} set", "{n} sets")}${bytes > 0 ? ` · ${bytesText(bytes)}` : ""}${!narrowed && projects.length > 1
    ? ` · ${tn(projects.length, "{n} source", "{n} sources")}` : ""}`;
}
