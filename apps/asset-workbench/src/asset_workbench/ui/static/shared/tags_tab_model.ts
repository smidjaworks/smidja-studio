// What the game place's tags tab (tags_tab.tsx) shows of the vocabulary: which rows a search
// and a show keep, how many each show holds, and the words a change and a removal say. Pure.

import { tn, tw, w } from "../lib/i18n.js";
import { placeHref } from "../lib/route.js";
import { term } from "./assets_search_model.js";

export type Vocabulary = Schema<"Vocabulary">;
export type TagRow = Schema<"TagRow">;
export type TagChange = Schema<"TagChange">;
export type TagShow = "all" | "alike" | "once";
export type TagStore = "catalog" | "assets" | "prompts" | "renders";

export const SHOWS: ReadonlyArray<[TagShow, string]> = [
  ["all", w("all")],
  ["alike", w("look alike")],
  ["once", w("used once")],
];
export const STORES: ReadonlyArray<[TagStore, string]> = [
  ["catalog", w("catalog")],
  ["assets", w("assets")],
  ["prompts", w("prompts")],
  ["renders", w("renders")],
];

// The assets on one tag, in every review state.
export const assetsHref = (tag: string): string => placeHref("assets", { state: "all", q: term("tag", tag) });

// How many items a change rewrote, for its toast ("merged pixelart into pixel-art on 12 items").
export function itemsOf(answer: TagChange): string {
  const count = Object.values(answer.done.changed || {}).reduce((sum, changed) => sum + changed, 0);
  return tn(count, "{n} item", "{n} items");
}

// What carries a tag, as the remove dialog's table; left out when nothing does (a tag made by hand).
export function carriedBy(row: TagRow): Array<[string, number]> | undefined {
  const goes = STORES.map(([id, label]): [string, number] => [tw(label), row[id]]).filter(([, count]) => count > 0);
  return goes.length ? goes : undefined;
}

// Each tag's look-alikes, by the tag to keep.
export const lookAlikes = (vocabulary: Vocabulary): Map<string, string[]> =>
  new Map(vocabulary.look_alike.map((group) => [group.tag, group.others]));

// The rows the show and the search keep.
export function shownRows(vocabulary: Vocabulary, groups: Map<string, string[]>, show: TagShow, query: string): TagRow[] {
  const needle = query.trim().toLowerCase();
  return vocabulary.tags
    .filter((row) => show === "all" || (show === "alike" ? groups.has(row.tag) : row.total === 1))
    .filter((row) => !needle || row.tag.includes(needle) || row.aliases.some((alias) => alias.includes(needle)));
}

// How many rows each show holds.
export const showCounts = (vocabulary: Vocabulary, groups: Map<string, string[]>): Record<TagShow, number> => ({
  all: vocabulary.tags.length, alike: groups.size, once: vocabulary.tags.filter((row) => row.total === 1).length,
});
