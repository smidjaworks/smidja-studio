// Searching the guide (design canvas 2026-11-17, T1), in the page: docs/guide/build.py writes
// every section of the app's and the tools' pages, and every run, to search.json (`page`,
// `anchor`, `title`, `page_title`, `text`, and a run's `seconds`); the workbench serves it with
// the guide, /guide/search.json (features/core/routes/guide.py). It is read once, when the
// first search field or the guide place is drawn. A search is a plain match, no library: every
// word typed must be in the section's heading or its words; a hit in the heading ranks first.
// The guide is English, so are the words matched; what is drawn around them is translated.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { getJson } from "./api.js";
import type { GuidePlace } from "./guide_link.js";

// One section of the guide, as search.json lists it.
export type GuideEntry = { page: string; anchor: string; title: string; page_title: string; text: string; seconds?: number };
// A section found: where it is, and the words around the first match.
export type GuideHit = { entry: GuideEntry; snippet: string };

const SNIPPET = 90; // characters of a section's words shown under its heading
const HITS_MAX = 12;

let reading: Promise<GuideEntry[]> | null = null;

// Every section, read once; a failed read is tried again by the next ask.
function guideEntries(): Promise<GuideEntry[]> {
  reading ??= getJson<GuideEntry[]>("/guide/search.json").catch(() => {
    reading = null;
    return [];
  });
  return reading;
}

// The guide's sections, [] until they are read (or when the guide has none).
export function useGuideEntries(): GuideEntry[] {
  const [entries, setEntries] = useState<GuideEntry[]>([]);
  useEffect(() => {
    let isLive = true;
    guideEntries().then((read) => { if (isLive) setEntries(read); });
    return () => { isLive = false; };
  }, []);
  return entries;
}

// The words of a search, lower-cased.
export const wordsOf = (query: string): string[] => query.toLowerCase().split(/\s+/).filter(Boolean);

// The part of `text` around where `word` is first found, with an ellipsis on a cut side.
export function snippetOf(text: string, word: string): string {
  const at = word ? text.toLowerCase().indexOf(word) : -1;
  if (at < 0) return text.length > SNIPPET ? text.slice(0, SNIPPET).trimEnd() + "…" : text;
  const start = Math.max(0, at - Math.floor(SNIPPET / 3));
  const end = Math.min(text.length, start + SNIPPET);
  return (start > 0 ? "…" : "") + text.slice(start, end).trim() + (end < text.length ? "…" : "");
}

// How well a section answers the words: 0 when one is missing, more when the heading holds them.
function scoreOf(entry: GuideEntry, words: string[]): number {
  const title = entry.title.toLowerCase();
  const text = entry.text.toLowerCase();
  let score = 1;
  for (const word of words) {
    if (title.includes(word)) score += title.startsWith(word) ? 3 : 2;
    else if (!text.includes(word)) return 0;
  }
  return score;
}

// The sections that hold every word of `query`, best first, the guide's order among equals.
export function searchGuide(entries: ReadonlyArray<GuideEntry>, query: string, max = HITS_MAX): GuideHit[] {
  const words = wordsOf(query);
  if (!words.length) return [];
  return entries
    .map((entry, at) => ({ entry, at, score: scoreOf(entry, words) }))
    .filter((found) => found.score > 0)
    .sort((a, b) => b.score - a.score || a.at - b.at)
    .slice(0, max)
    .map(({ entry }) => ({ entry, snippet: snippetOf(entry.text, firstFound(entry.text, words)) }));
}

// The first of `words` that `text` holds, or "".
const firstFound = (text: string, words: ReadonlyArray<string>): string =>
  words.find((word) => text.toLowerCase().includes(word)) ?? "";

// Where a section is in the guide.
export const placeOfEntry = (entry: GuideEntry): GuidePlace => ({ page: entry.page, anchor: entry.anchor });
