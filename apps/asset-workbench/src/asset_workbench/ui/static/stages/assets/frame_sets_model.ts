// What the frame sets place (frame_sets.tsx) lists, worked out from the server's overview: every
// set of the sources shown, in the chosen order, then narrowed by the words and the filter.
// Pure, so the place's hook only gathers.

import { bytesText, queryWords } from "../../lib/format.js";
import { tn, w } from "../../lib/i18n.js";

type Overview = Schema<"FrameSetsOverview">;
export type FrameSource = Overview["projects"][number];
// A set as the place shows it: the server's, with its source's label (`sourceLabel`) and folder
// (`project_path`, what every call about the set takes as its `project`), and whether
// another set was made from it.
export type ListedSet = Schema<"SizedFrameSet"> & { sourceLabel: string; project_path: string; project_id: string; parent_of: boolean };
// A set opened on its stage, or one of its sheets.
export type OpenedSet = { project_path: string; set: string; sheet?: string };
// What removing a set reads of it, and what the remove sheet is given for each.
export type RemovableSet = Pick<ListedSet, "name" | "external" | "project_path"> & { project_id?: string };
export type SetToRemove = { name: string; project: string; game?: string };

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
  { id: "name", label: w("name"), by: (a, b) => a.name.localeCompare(b.name) || a.sourceLabel.localeCompare(b.sourceLabel) },
];

export const keyOf = (set: ListedSet): string => `${set.path}\n${set.name}`;
export const sizeLine = (set: ListedSet): string => `${tn(set.count, "{n} frame", "{n} frames")}${set.bytes != null ? ` · ${bytesText(set.bytes)}` : ""}`;
// The sets of a list the remove sheet can take: not a folder opened as it is.
export const removable = (list: RemovableSet[]): SetToRemove[] =>
  list.filter((set) => !set.external).map((set) => ({ name: set.name, project: set.project_path, game: set.project_id }));

// Every set of the sources shown (one, when narrowed), in the order chosen.
export function listedSets(projects: FrameSource[], narrowed: FrameSource | null, sort: string): ListedSet[] {
  const order = (SORTS.find((each) => each.id === sort) || SORTS[0]).by;
  return projects
    .filter((source) => !narrowed || source === narrowed)
    .flatMap((source) => source.sets.map((set) => ({
      ...set, sourceLabel: source.label, project_path: source.path, project_id: source.id, parent_of: source.sets.some((other) => other.from === set.name),
    })))
    .sort(order);
}

// The sets whose name, source or origin hold every word typed.
export function matchingSets(all: ListedSet[], query: string): ListedSet[] {
  const words = queryWords(query);
  return all.filter((set) => words.every((word) => `${set.name} ${set.sourceLabel} ${set.from || ""}`.toLowerCase().includes(word)));
}

export const filterTest = (filter: string): ((set: ListedSet) => boolean) =>
  FILTERS.find((each) => each.id === filter)?.test || (() => true);

export const countOf = (matched: ListedSet[], filter: SetFilter): number =>
  filter.test ? matched.filter(filter.test).length : matched.length;

// The layouts of the sets (build places rethink canvas 2026-11-17, B): one grid, by source, or as
// one tree by character (sets and characters canvas 2026-11-23, C1; sets_by_character.tsx).
export const LAYOUTS: [string, string][] = [["grid", w("grid")], ["source", w("by source")], ["character", w("by character")]];

// A sheet of the game's, with the folder of the project it is in.
export type ListedSheet = Schema<"SheetRow"> & { project_path: string };
// `sheets` are packed from a set of the group; `alsoOn` hold one of its sets but are packed from
// another group's (a sheet holding two sets shows under the first, and is named under the others).
export type SourceGroup = { key: string; label: string; sets: ListedSet[]; sheets: ListedSheet[]; alsoOn: ListedSheet[] };

export const listedSheets = (projects: FrameSource[], narrowed: FrameSource | null): ListedSheet[] =>
  projects.filter((source) => !narrowed || source === narrowed)
    .flatMap((source) => (source.sheets || []).map((row) => ({ ...row, project_path: source.path })));

function withSheets(group: SourceGroup, sheets: ListedSheet[]): SourceGroup {
  const names = new Set(group.sets.map((set) => set.name));
  const here = sheets.filter((row) => row.project_path === group.sets[0].project_path);
  return {
    ...group,
    sheets: here.filter((row) => names.has(row.set)),
    alsoOn: here.filter((row) => !names.has(row.set) && row.sets.some((name) => names.has(name))),
  };
}

// A set by its source and name: two sources may each have a set `walk`.
const nameKey = (projectPath: string, name: string): string => `${projectPath}\n${name}`;

// The set a chain of "made from" starts at, among the sets of its own source listed (itself when
// its parent is not).
function rootOf(set: ListedSet, byName: Map<string, ListedSet>): ListedSet {
  let at = set;
  const seen = new Set([at.name]);
  let parent = at.from ? byName.get(nameKey(at.project_path, at.from)) : undefined;
  while (parent && !seen.has(parent.name)) {
    at = parent;
    seen.add(at.name);
    parent = at.from ? byName.get(nameKey(at.project_path, at.from)) : undefined;
  }
  return at;
}

// The sets shown, grouped by what they came from: the clip or folder the first of their chain was
// taken from (`origin`), else that first set itself, each within its own source. In the order the
// groups first appear; in a group, the first of the chain first.
export function sourceGroups(shown: ListedSet[], all: ListedSet[], sheets: ListedSheet[] = []): SourceGroup[] {
  const byName = new Map(all.map((set) => [nameKey(set.project_path, set.name), set]));
  const groups = new Map<string, SourceGroup>();
  for (const set of shown) {
    const root = rootOf(set, byName);
    const key = nameKey(root.project_path, root.origin ? `origin:${root.origin}` : `set:${root.name}`);
    const group = groups.get(key) ?? { key, label: root.origin || root.name, sets: [], sheets: [], alsoOn: [] };
    groups.set(key, group);
    if (set === root) group.sets.unshift(set);
    else group.sets.push(set);
  }
  return [...groups.values()].map((group) => withSheets(group, sheets));
}

// The sets shown in the order their layout draws them, which the cursor and the viewer walk.
export const orderedSets = (layout: string, shown: ListedSet[], all: ListedSet[]): ListedSet[] =>
  (layout === "source" ? sourceGroups(shown, all).flatMap((group) => group.sets) : shown);
