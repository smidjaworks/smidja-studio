// The assets place's search grammar as the page reads and writes it (catalog/library_query.py
// on the server; assets_search.tsx draws the box): the terms of a text, the text with a key's
// values replaced or one term toggled, the box's offers from the server's facets, and the words
// a run's head and a count say. Pure.

import { toggledIn } from "../lib/collections.js";
import { runLabel } from "./gallery_scope_model.js";
import { t, tn, tw, w } from "../lib/i18n.js";

// The server's counts the box offers from; a project is a [name, count] pair, or a bare name
// from before projects were counted.
export type SearchFacets = {
  tags?: Array<[string, number]>;
  projects?: Array<[string, number | null] | string>;
  pipelines?: Array<[string, number]>;
  tabs?: Array<[string, number]>;
  runs?: Array<[string, string | null, number, string | null]>;
  missing?: number;
  imported?: number;
  starred?: number;
};

// The most values of one group the server counts at once.
export const GROUP_MOST = 500;

type Counts = Answer<"assetsCounts">;
// The values of one of the counted groups, none for one not asked.
export const groupOf = (counts: Counts, group: string): Counts["groups"][string]["items"] => counts.groups[group]?.items ?? [];
// How many carry `value` in a group.
export const countIn = (counts: Counts, group: string, value: string): number =>
  groupOf(counts, group).find((one) => one.value === value)?.count ?? 0;

// One term: `raw` as typed, minus for a "-" in front, the key (lower case, "" for a word) and the value.
type Term = { raw: string; minus: boolean; key: string; value: string };

// What the box offers as it is typed.
export type Offer = { value: string; label: string; desc: string; partial?: boolean };

// The keys that stand as chips (library_query's terms). state: and kind: are the place's own
// controls, so they never show in the box.
export const SEARCH_KEYS = [
  "tag", "project", "label", "starred", "imported", "missing", "pipeline", "tab", "run", "seed", "busy", "date",
  "size", "w", "h", "bytes", "used", "from", "like", "character",
];
// The keys offered as the first letters are typed, with what each takes.
const KEY_HINTS: ReadonlyArray<[string, string]> = [
  ["tag", w("a tag")], ["project", w("the project it was made in")], ["pipeline", w("the pipeline that made it")],
  ["tab", w("a generate tab")], ["run", w("one run")], ["seed", w("a seed, or a..b")], ["starred", w("yes")], ["imported", w("yes: a file from disk")],
  ["busy", w("yes: a busy background")], ["missing", w("yes: the file is gone")], ["date", w("today, yesterday, week, a day, a..b")],
  ["size", w("square, tall, wide or >=N")], ["w", w(">N, <N or N pixels")], ["h", w(">N, <N or N pixels")],
  ["bytes", w(">2mb")], ["used", w("catalog, board, frameset or none")], ["character", w("a character's name")],
];

const TERM = /(-?)(?:([A-Za-z]+):)?(?:"([^"]*)"|(\S+))/g;

// A value as a term spells it: quoted when it holds a space.
export const term = (key: string, value: string): string => `${key}:${/\s/.test(value) ? `"${value}"` : value}`;

// The terms of `text`, in order.
export function termsOf(text: string | null | undefined): Term[] {
  return [...String(text ?? "").matchAll(TERM)].map(([raw, minus, key, quoted, bare]) => ({
    raw, minus: minus === "-", key: (key || "").toLowerCase(), value: (quoted ?? bare ?? "").trim(),
  }));
}

// The values `text` gives `key` (minus ones apart when `minus`).
export function valuesOf(text: string, key: string, minus = false): string[] {
  return termsOf(text).filter((found) => found.key === key && found.minus === minus).map((found) => found.value);
}

// `text` with `key`'s terms (of that sign) replaced by one per value, at the end.
export function withValues(text: string, key: string, values: ReadonlyArray<string>, minus = false): string {
  const kept = termsOf(text).filter((found) => !(found.key === key && found.minus === minus)).map((found) => found.raw);
  return [...kept, ...values.map((value) => (minus ? "-" : "") + term(key, value))].join(" ").trim();
}

// `text` with the term `raw` added, or taken out when it is there.
export function toggled(text: string, raw: string): string {
  const all = termsOf(text).map((found) => found.raw);
  return toggledIn(all, raw).join(" ").trim();
}

// How many terms of `text` are a filter (a key), not a word.
export const filterCount = (text: string): number => termsOf(text).filter((found) => found.key).length;

// The projects as [name, count] pairs, a bare name counting as unknown.
export const projectPairs = (facets: SearchFacets): Array<[string, number | null]> =>
  (facets.projects || []).map((project) => (Array.isArray(project) ? project : [project, null]));

const countWord = (count: number | null | undefined): string => (count == null ? "" : String(count));

// One key's values as offers, with how many hold each.
const valueOffers = (key: string, rows: ReadonlyArray<[string, number | null]>, label = (value: string) => value): Offer[] =>
  rows.map(([value, count]) => ({ value: term(key, value), label: `${key}:${label(value)}`, desc: countWord(count) }));

// Fixed values of a key, offered with no count.
const plainOffers = (key: string, values: ReadonlyArray<string>): Offer[] =>
  values.map((value) => ({ value: term(key, value), label: `${key}:${value}`, desc: "" }));

// The box's offers: the keys as they are typed, then each key's values with how many hold it.
export function offers(facets: SearchFacets, tabNames: Record<string, string>): Offer[] {
  return [
    ...KEY_HINTS.map(([key, what]) => ({ value: key + ":", label: key + ":", desc: tw(what), partial: true })),
    ...valueOffers("tag", facets.tags || []),
    ...valueOffers("project", projectPairs(facets)),
    ...valueOffers("pipeline", facets.pipelines || []),
    ...valueOffers("tab", facets.tabs || [], (id) => (tabNames[id] ? `${id} (${tabNames[id]})` : id)),
    ...(facets.runs || []).map(([run, , count]) => ({ value: term("run", run), label: `run:${runLabel(run)}`, desc: countWord(count) })),
    ...plainOffers("used", ["catalog", "board", "frameset", "none"]),
    ...plainOffers("date", ["today", "yesterday", "week"]),
    ...plainOffers("size", ["square", "tall", "wide"]),
  ];
}

// What a run is called in a group's head: its time, and the tab it ran in.
export function runTitle(run: string | null | undefined, tab: string | null | undefined, tabNames: Record<string, string>): string {
  const when = run ? runLabel(run) : t("no run");
  return tab && tabNames[tab] ? `${when} · ${tabNames[tab]}` : when;
}

export const countText = (count: number): string => tn(count, "{n} asset", "{n} assets");
