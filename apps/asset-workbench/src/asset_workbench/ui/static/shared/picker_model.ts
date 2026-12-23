// What the shared picker (picker.tsx) offers and how it groups and words it, apart from drawing:
// each place's pictures as picker items, the groups a tab shows, and what a tile says.
//
// An item is its record with two fields added: `from` (render, library or frameset) and `key`
// (sources.ts keyOf), because a render's id and a library entry's id can be the same string.

import { groupByRun, runLabel } from "./gallery_scope.js";
import { keyOf, assetKindWord } from "./sources.js";
import { bytesText, dayText, folderName, sizeText } from "../lib/format.js";
import { t, tn, w } from "../lib/i18n.js";

export type PickerItem = {
  from: string;
  key: string;
  id: string;
  label?: string;
  prompt?: string;
  file?: string;
  seed?: number | null;
  kind?: string;
  created?: string;
  starred?: boolean;
  project?: string;
  group?: string;
  count?: number;
  width?: number | null;
  height?: number | null;
  file_size?: number;
  params?: { workflow?: string } | null;
  tab?: string;
  media?: string;
  [field: string]: unknown;
};

export type PlaceId = "all" | "renders" | "library" | "frameset" | "disk";
// A place the caller fills itself: its label and its items, null while they load.
export type CustomPlace = { label: string; items: PickerItem[] | null };
// A group of tiles under a heading (no heading for a plain list).
export type PickerGroup = { id: string; title: string | null; hint?: string; items: PickerItem[] };

type RenderImage = Schema<"Render">;
type LibraryEntry = Schema<"LibraryEntry">;
type FrameSetProject = { path: string; label: string; sets: { id?: string | null; name: string; count: number }[] };

// Each place's tab label and the kind its items have.
export const TABS: Record<PlaceId, [string, string | null]> = {
  all: [w("all"), null],
  renders: [w("renders"), "render"], library: [w("assets"), "library"], frameset: [w("frame sets"), "frameset"], disk: [w("from disk"), null],
};

export const ofRenders = (list: ReadonlyArray<RenderImage>): PickerItem[] =>
  list.map((raw) => ({ ...raw, from: "render", key: keyOf({ kind: "render", id: raw.id }) }));

// Newest saved first.
export const ofLibrary = (list: ReadonlyArray<LibraryEntry>): PickerItem[] =>
  [...list].sort((a, b) => String(b.created || "").localeCompare(String(a.created || "")))
    .map((raw) => ({ ...raw, from: "library", key: keyOf({ kind: "library", id: raw.id }) }));

export const ofSets = (projects: ReadonlyArray<FrameSetProject>): PickerItem[] => projects.flatMap((project) => project.sets.map((set) => ({
  from: "frameset", id: set.name, set_id: set.id ?? null, project: project.path, group: project.label, count: set.count, starred: false, prompt: "",
  label: set.name, key: keyOf({ kind: "frameset", ref: set.name, project: project.path }),
})));

// Renders under their runs, newest first.
function runGroups(shown: PickerItem[]): PickerGroup[] {
  return groupByRun(shown).map((group: { id: string | null; pipelines: Set<string>; items: PickerItem[] }) => ({
    id: group.id || "none", title: group.id ? runLabel(group.id) : t("other renders"),
    hint: `${[...group.pipelines].join(", ") || t("unknown pipeline")} · ${tn(group.items.length, "{n} image", "{n} images")}`, items: group.items,
  }));
}

// Frame sets under their project.
function projectGroups(shown: PickerItem[]): PickerGroup[] {
  const byProject = new Map<string, PickerItem[]>();
  for (const item of shown) byProject.set(item.group || "", [...(byProject.get(item.group || "") || []), item]);
  return [...byProject].map(([title, items]) => ({ id: title, title, hint: String(items.length), items }));
}

// The assets first, then the renders under their runs (a shelf's *all*).
function allGroups(shown: PickerItem[]): PickerGroup[] {
  const kept = shown.filter((item) => item.from === "library");
  const renders = shown.filter((item) => item.from !== "library");
  return [...(kept.length ? [{ id: "kept", title: t("kept in assets"), hint: String(kept.length), items: kept }] : []), ...runGroups(renders)];
}

// Renders sit under their runs, newest first; a library is one list, or its starred first; frame sets
// sit under their project.
export function groupsOf(tab: string, shown: PickerItem[], starredFirst: boolean): PickerGroup[] {
  if (tab === "all") return allGroups(shown);
  if (tab === "renders") return runGroups(shown);
  if (tab === "frameset") return projectGroups(shown);
  const starred = starredFirst ? shown.filter((item) => item.starred) : [];
  if (starred.length === 0) return [{ id: "all", title: null, items: shown }];
  return [{ id: "starred", title: t("Starred"), hint: t("{n} · the ones you starred in assets", { n: starred.length }), items: starred },
    { id: "rest", title: t("Everything else"), hint: String(shown.length - starred.length), items: shown.filter((item) => !item.starred) }]
    .filter((group) => group.items.length > 0);
}

// A render is told by its seed; a picture added to the gallery from disk has none and goes by its name.
const captionOf = (item: PickerItem): string => (item.from === "render" && item.seed != null ? t("seed {seed}", { seed: item.seed })
  : item.label || item.project || folderName(item.file) || item.id);
const subOf = (item: PickerItem): string => (item.from === "frameset" ? tn(item.count || 0, "{n} frame", "{n} frames")
  : item.from === "library" && item.kind && item.kind !== "still" ? assetKindWord(item.kind) : "");
export const nameOf = (item: PickerItem): string => item.label || item.prompt || folderName(item.file) || item.id;

// What a tile says, by the pickers' parts (show…, settings › gallery): the first word is the
// caption, the rest its small line.
export const wordsOf = (item: PickerItem, on: Set<string>): string[] => {
  const said = [
    on.has("title") && captionOf(item),
    on.has("seed") && item.seed != null && t("seed {seed}", { seed: item.seed }),
    on.has("kind") && (subOf(item) || assetKindWord(item.kind)),
    on.has("date") && item.created != null && dayText(item.created),
    on.has("size") && sizeText(item.width, item.height),
    on.has("file_size") && item.file_size != null && bytesText(item.file_size),
    on.has("pipeline") && item.params && item.params.workflow,
    on.has("tab") && item.tab && t("tab {id}", { id: item.tab }),
  ].filter((word): word is string => !!word);
  return [...new Set(said)];
};

// What a tile is called for a screen reader: its name, starred, chosen (and where in the order).
export function tileLabel(item: PickerItem, refused: string | null, chosenAt: number, isMulti: boolean): string {
  if (refused) return `${nameOf(item)}: ${refused}`;
  const name = item.starred ? t("{name}, starred", { name: nameOf(item) }) : nameOf(item);
  if (chosenAt < 0) return name;
  return isMulti ? t("{name}, chosen {n}", { name, n: chosenAt + 1 }) : t("{name}, chosen", { name });
}
