// The assets place's words and rules apart from its drawing (assets.tsx and its parts): the
// states, kinds, layouts and sorts it offers, the search term a state adds, how the shown rows
// are laid out and in what order, and what a picture hands the view and moves dialogs.

import { t, tw, w } from "../../lib/i18n.js";
import { isChoiceOf } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import { sameFolder } from "../../lib/system.js";
import { assetWhat } from "../../shared/asset_tile.js";
import { countIn, groupOf, termsOf } from "../../shared/assets_search_model.js";
import { groupByPrompt } from "../../shared/gallery_scope.js";
import type { PromptGroup } from "../../shared/gallery_scope_model.js";
import { hasSweeps, sweepGroups } from "../gallery_sweeps.js";
import type { SweepLayout } from "../gallery_sweeps.js";
import { lookGroups } from "../gallery_looks.js";
import type { RotateSource } from "../../shared/rotate_model.js";
import type { MakeSubject } from "../../shared/make_list.js";
import { isPicture } from "../../shared/pipeline_kind.js";
import { sourceIn, standBeside } from "./beside.js";
import type { SortValue } from "../../lib/table_sort.js";

// An asset as the place lists it: a library row, a render's with its run, tab and state.
export type Entry = Schema<"LibraryEntry">;
// What the place counts: each group's values with how many carry them.
export type Facets = {
  kinds: Record<string, number>; states: Record<Exclude<StateId, "all">, number>;
  projects: [string, number][]; tabs: [string, number][]; pipelines: [string, number][]; tags: [string, number][]; characters: [string, number][];
  runs: [string, string | null, number, string | null][]; starred: number; imported: number; missing: number;
};
export type StateId = "to_review" | "kept" | "dropped" | "all";
export type NextState = BodyOf<"setAssetState">["state"];
export type Layout = "grid" | "run" | "prompt" | "look" | "sweep";
// Tiles, or the details view's table (desktop look canvas 2026-12-04, L2).
export type View = "tiles" | "details";

export const PAGE = 120;

export const GESTURES: [string, string][] = [[w("click"), w("select one")], [w("ctrl-click"), w("add or take one")],
  [w("shift-click"), w("select up to here")], [w("right-click"), w("menu")]];

export const STATES: [StateId, string][] = [
  ["to_review", w("to review")],
  ["kept", w("kept")],
  ["dropped", w("dropped")],
  ["all", w("all")],
];
// A row's state in words; one with none recorded is kept.
export const stateWord = (state: string | null | undefined): string => tw((STATES.find(([id]) => id === (state || "kept")) || [null, ""])[1]);
export const STATE_TERM: Record<StateId, string> = { to_review: "state:review", kept: "state:kept", dropped: "state:dropped", all: "state:all" };
export const FRAME_SETS = "frameset";
export const KINDS = [
  { id: "all", label: w("all") },
  { id: "still", label: w("stills") },
  { id: "clip", label: w("clips"), ifAny: true },
  // The game's frame sets (build places rethink canvas 2026-11-17, K): not assets of the list,
  // the frame sets place's tiles under the chips (sets_in_assets.tsx).
  { id: FRAME_SETS, label: w("frame sets"), ifAny: true },
  { id: "track", label: w("tracks"), ifAny: true },
  { id: "sheet", label: w("sheets"), ifAny: true },
  { id: "animation", label: w("animations"), ifAny: true },
];
export const LAYOUTS: [Layout, string][] = [["grid", w("grid")], ["run", w("by run")], ["prompt", w("by prompt")], ["look", w("by look")], ["sweep", w("by sweep")]];
export const SORTS: [string, string][] = [["newest", w("newest first")], ["oldest", w("oldest first")], ["starred", w("starred first")]];
export const VIEWS: View[] = ["tiles", "details"];

export const isState = (value: unknown): value is StateId => STATES.some(([id]) => id === value);
export const isSort = (value: unknown): value is string => SORTS.some(([id]) => id === value);
export const isLayout = isChoiceOf(LAYOUTS);
export const isView = (value: unknown): boolean => VIEWS.includes(value as View);

// The groups the filters offer from; the states are counted apart, within every other filter.
export const OFFERED_GROUPS = ["kinds", "projects", "tabs", "runs", "pipelines", "characters", "tags", "marks"];

// What the search itself says of the state or the kind: a term of its own typed in the box stands
// in the picker's stead. The one it names (a state by any of its words), null for several.
const STATE_WORDS: Record<string, StateId> = { review: "to_review", to_review: "to_review", kept: "kept", dropped: "dropped", all: "all" };
export const saysOwn = (query: string, key: "state" | "kind"): boolean => termsOf(query).some((one) => one.key === key);
export function shownPick<T extends string>(query: string, key: "state" | "kind", picked: T): T | null {
  if (!saysOwn(query, key)) return picked;
  const asked = termsOf(query).filter((one) => one.key === key).flatMap((one) => (one.minus ? [] : one.values));
  return asked.length === 1 ? (STATE_WORDS[asked[0]] ?? asked[0]) as T : null;
}

// The server's counts as the place reads them; a group not asked, or not answered yet, is empty.
export function facetsOf(answer: Answer<"assetsCounts"> | null): Facets {
  const counts = answer ?? { count: 0, groups: {} };
  const pairs = (group: string) => groupOf(counts, group).map((one): [string, number] => [one.value, one.count]);
  const count = (group: string, value: string) => countIn(counts, group, value);
  return {
    kinds: Object.fromEntries(pairs("kinds")),
    states: { to_review: count("states", "to_review"), kept: count("states", "kept"), dropped: count("states", "dropped") },
    projects: pairs("projects"), tabs: pairs("tabs"), pipelines: pairs("pipelines"), tags: pairs("tags"), characters: pairs("characters"),
    runs: groupOf(counts, "runs").map((run) => [run.value, run.tab ?? null, run.count, run.newest ?? null]),
    starred: count("marks", "starred"), imported: count("marks", "imported"), missing: count("marks", "missing"),
  };
}

// Whether a picture is a render of the open project's (`folder`): only those build, compare and
// edit. An asset kept from a render deleted since is the library's file alone.
export const hereIn = (folder: string | null | undefined) => (item: Entry): boolean =>
  !!item.render_id && !item.render_deleted && !!folder && sameFolder(item.project_path, folder);

// What a group's renders were made from, when they are one edit's or one variant's results
// (gaps canvas 6B): the pictures (render ids), and the words asked.
type GroupSource = { images: string[]; instruction: string; isVariant: boolean };
export type RunGroup = { key: string; id: string; tab: string | null; items: Entry[]; source: GroupSource | null };

// An edit of a picture, as its result holds it (a frame set's edit names a set instead).
const editOf = (item: Entry) => (item.edit && item.edit.image ? item.edit : null);

function sourceOf(items: Entry[]): GroupSource | null {
  const first = editOf(items[0]);
  if (!first) return null;
  const images = [...new Set(items.map((item) => editOf(item)?.image).filter((image): image is string => !!image))];
  return { images, instruction: first.instruction || "", isVariant: !!first.variant };
}

const NONE_BESIDE: ReadonlyMap<string, string> = new Map();

// The group a row falls in when laid out by run: its edit's (by the words asked), else its run's.
export function groupKeyOf(item: Entry): string {
  const edit = editOf(item);
  return edit ? `\n${edit.variant ? "variant" : "edit"}\n${edit.instruction || ""}` : item.run || "";
}

// The tiles under the run that made them, newest run first; what no run made comes last. One
// edit's results are a group of their own, by the words asked: each of its renders is a run of
// its own on the line, and the group stands where the first of them met does. One that landed
// beside its source (beside.ts) is in the source's group.
export function groupByRun(items: Entry[], beside: ReadonlyMap<string, string> = NONE_BESIDE): RunGroup[] {
  const groups = new Map<string, RunGroup>();
  const rows = new Map(items.map((item) => [item.id, item]));
  const standsIn = (item: Entry): Entry => { const source = sourceIn(rows, item, beside); return source ? standsIn(source) : item; };
  for (const item of items) {
    const first = standsIn(item);
    const id = first.run || "";
    const key = groupKeyOf(first);
    const group = groups.get(key) || { key, id, tab: first.tab || null, items: [], source: null };
    groups.set(key, group);
    group.items.push(item);
  }
  for (const group of groups.values()) group.source = sourceOf(group.items.filter((item) => standsIn(item) === item));
  return [...groups.values()].sort((a, b) => (!a.id ? 1 : !b.id ? -1 : b.id.localeCompare(a.id)));
}

// What is shown, laid out by run, by prompt, by look or by sweep (or as a grid), and the order
// the tiles are met in down the page, which the cursor and the viewer walk.
export type Laid = {
  runs: RunGroup[] | null;
  prompts: PromptGroup<Entry>[] | null;
  sweeps: SweepLayout | null;
  lookLayout: ReturnType<typeof lookGroups<Entry>> | null;
  ordered: Entry[];
};

export function laidOut(shown: Entry[], layout: string, looks: Parameters<typeof lookGroups>[0], unfolded: ReadonlySet<number | null>, beside: ReadonlyMap<string, string> = NONE_BESIDE): Laid {
  const inPlace = standBeside(shown, beside);
  const runs = layout === "run" ? groupByRun(inPlace, beside) : null;
  // "By prompt" lays the renders out under the prompt row that made them (a render's
  // prompt_index); takes from before the prompt was edited stay folded until asked for.
  const prompts = layout === "prompt" ? groupByPrompt(shown) : null;
  // The sweeps read a library row as the render it was kept from (the same marks and params).
  const sweeps = layout === "sweep" && hasSweeps(asRenders(shown)) ? sweepGroups(asRenders(shown)) : null;
  const laidLooks = layout === "look" ? lookGroups(looks, shown) : null;
  const ordered = runs ? runs.flatMap((g) => g.items)
    : prompts ? prompts.flatMap((g) => (unfolded.has(g.index) ? [...g.items, ...g.earlier] : g.items))
    : sweeps ? [...sweeps.groups.flatMap((g) => g.items), ...sweeps.ungrouped] as unknown as Entry[] // the rows handed in, grouped
    : laidLooks ? [...laidLooks.groups.flatMap((g) => g.items), ...laidLooks.ungrouped]
    : inPlace;
  return { runs, prompts, sweeps, lookLayout: laidLooks, ordered };
}

// A library row where the sweeps take a render: they read only its id and its sweep's marks.
export const asRenders = (entries: Entry[]): Schema<"Render">[] => entries as unknown as Schema<"Render">[];

// The pipeline a row was made with, null for one no pipeline made.
export const pipelineOf = (item: Entry): string | null => item.params?.workflow || null;

// Why a turned or edited picture cannot be saved in the place of the one it is of; null when it can.
export const replaceWhyOf = (isKept: boolean): string | null =>
  (isKept ? null : t("only a kept asset is replaced; keep it first, or save as a new asset"));

// A row as the make list reads it (shared/make_list.tsx).
export const makeSubject = (item: Entry, isHere: boolean): MakeSubject => ({ ...pictureSource(item, isHere), isPicture: isPicture(item) });

// Why *again, new seed…* cannot be asked of a row: no pipeline made it (a file from disk, a
// recoloured or turned copy). What else is in the way, the dialog says.
export function whyNotAgain(item: Entry): string | null {
  const params = item.params || {};
  return params.made_with || params.workflow ? null : t("no pipeline made this, so it cannot be made again");
}

// What the view and moves dialogs start from: a render held here (not kept yet) as the render, else
// the library entry.
export function pictureSource(item: Entry, isHere: boolean): RotateSource {
  if (isHere && item.state !== "kept" && item.render_id) {
    return { key: item.render_id, name: item.label || assetWhat(item), render: item.render_id, seed: item.seed ?? null,
      thumb: api.library.thumbUrl(item.id, 320), step: item.label ? assetWhat(item) : "" };
  }
  return { key: "library:" + item.id, name: item.label || assetWhat(item, { seed: false }), library: item.id,
    seed: item.seed ?? null, thumb: api.library.thumbUrl(item.id, 320), step: "" };
}

// A sweep's mark on a row: its settings and this cell's values (gallery_sweeps.tsx).
type SweepMark = { axes: { label: string }[]; values: number[] };
const sweepMarkOf = (item: Entry): SweepMark | null => ((item.params && item.params.sweep) as SweepMark | undefined) || null;

// A row's value for one swept setting (`label`), or null when no sweep set it.
export function sweptValue(item: Entry, label: string): number | null {
  const mark = sweepMarkOf(item);
  const at = mark ? mark.axes.findIndex((axis) => axis.label === label) : -1;
  return mark && at >= 0 ? mark.values[at] ?? null : null;
}

// The settings the rows' sweeps swept, in the order first met: the details view's sweep columns.
export const sweptLabels = (items: ReadonlyArray<Entry>): string[] =>
  [...new Set(items.flatMap((item) => (sweepMarkOf(item)?.axes ?? []).map((axis) => axis.label)))];

export const SWEPT = "swept:";

// The words a tab's or a pipeline's cell shows for its id, so the column sorts by what it shows.
export type ColumnNames = { tab: (id: string) => string; pipeline: (workflow: string) => string };

// What a column of the details view sorts a row by (lib/table_sort.ts): its words or its number.
export function columnValue(item: Entry, column: string, names?: ColumnNames): SortValue {
  const params = item.params || {};
  if (column.startsWith(SWEPT)) return sweptValue(item, column.slice(SWEPT.length));
  if (column === "title") return item.label || item.prompt || null;
  if (column === "seed") return item.seed ?? null;
  if (column === "kind") return item.kind || "still";
  if (column === "size") return (item.width || params.width || 0) * (item.height || params.height || 0) || item.count || null;
  if (column === "file_size") return item.file_size ?? null;
  if (column === "pipeline") return params.workflow ? names?.pipeline(params.workflow) ?? params.workflow : null;
  if (column === "tab") return item.tab ? names?.tab(String(item.tab)) ?? Number(item.tab) : null;
  if (column === "state") return item.state || null;
  return null;
}
