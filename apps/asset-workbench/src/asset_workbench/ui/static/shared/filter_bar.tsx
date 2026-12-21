// Narrowing a list of pictures by star, tag and words: the filter's shape and how it is applied
// (client-side, over the list the page holds; the library asks the server and passes its counts
// in), the bar over the grid, and what the grid shows when the filter hides everything.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { toggledIn } from "../lib/collections.js";
import { Segmented } from "../ui/toggles.js";
import { TextField } from "../ui/fields.js";
import { IconImage, IconStar } from "../ui/icons.js";
import { Chip } from "../ui/chip.js";
import { NoMatch } from "../ui/empty.js";
import { listText, t } from "../lib/i18n.js";

// A picture as the filter reads it.
export type FilterItem = { tags?: unknown; prompt?: string | null; label?: string | null; seed?: number | string | null; starred?: boolean | null };

export type Filter = { starredOnly: boolean; tags: string[]; text: string };

// [tag, count]
export type TagCount = [string, number];

export function tagsOf(item: FilterItem): string[] {
  return Array.isArray(item.tags) ? item.tags as string[] : [];
}

// [name, count] pairs, most used first.
function tagCounts(items: ReadonlyArray<FilterItem>): TagCount[] {
  const counts = new Map<string, number>();
  for (const item of items) for (const tag of tagsOf(item)) counts.set(tag, (counts.get(tag) || 0) + 1);
  return [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}

export const NO_FILTER: Filter = { starredOnly: false, tags: [], text: "" };

function isFiltering(filter: Filter): boolean {
  return filter.starredOnly || filter.tags.length > 0 || filter.text.trim() !== "";
}

// What a search looks through: the prompt, its label, the seed and the tags.
function haystack(item: FilterItem): string {
  return [item.prompt, item.label, item.seed, ...tagsOf(item)].filter((part) => part != null).join("\n").toLowerCase();
}

// A picked tag narrows the list: an image must carry every one of them. The
// search text narrows it too: every word typed has to appear somewhere.
export function applyFilter<T extends FilterItem>(items: ReadonlyArray<T>, filter: Filter): T[] {
  const words = filter.text.toLowerCase().split(/\s+/).filter(Boolean);
  return items.filter(
    (item) =>
      (!filter.starredOnly || item.starred) &&
      filter.tags.every((tag) => tagsOf(item).includes(tag)) &&
      (words.length === 0 || words.every((word) => haystack(item).includes(word)))
  );
}

const SHOWN_TAGS = 10;

// `searchable` adds a search box over the prompt, label, seed and tags. The
// library has its own search (it also looks through project names), so it leaves this off.
// `totals` ({ all, starred, tags }) stands in for counting `items`, when the page holds only some.
type FilterTotals = { all: number; starred: number; tags: TagCount[] };

type FilterBarProps = {
  items: ReadonlyArray<FilterItem>;
  totals?: FilterTotals | null;
  filter: Filter;
  onChange: (filter: Filter) => void;
  shown: number;
  searchable?: boolean;
  // The star as one chip, not *all / starred*: beside another switch that says *all* (a shelf's).
  starChip?: boolean;
};

// The tag chips a bar shows: the most used (or those matching `needle`), and the picked ones the
// search would hide, which stay in view; `hidden` is how many more there are.
function chipsOf(counts: TagCount[], needle: string, pickedTags: string[]) {
  const matching = counts.filter(([tag]) => !needle || tag.includes(needle));
  const chips = needle ? matching : counts.slice(0, SHOWN_TAGS);
  const picked = counts.filter(([tag]) => pickedTags.includes(tag) && !chips.some(([chipTag]) => chipTag === tag));
  return { chips, picked, hidden: needle ? 0 : counts.length - chips.length };
}

export function FilterBar({ items, totals, filter, onChange, shown, searchable = false, starChip = false }: FilterBarProps): JSX.Element {
  const [query, setQuery] = useState("");
  const counts = totals ? totals.tags : tagCounts(items);
  const starCount = totals ? totals.starred : items.filter((item) => item.starred).length;
  const all = totals ? totals.all : items.length;
  const { chips, picked, hidden } = chipsOf(counts, query.trim().toLowerCase(), filter.tags);
  const toggleTag = (tag: string) =>
    onChange({
      ...filter,
      tags: toggledIn(filter.tags, tag),
    });

  return <div class="fbar" role="group" aria-label={t("filter by star and tag")}>
    {searchable && <TextField bare type="search" className="fbar-search" label={t("search prompts, tags and seeds")}
      placeholder={t("search prompts, tags, seeds")} value={filter.text}
      onInput={(event) => onChange({ ...filter, text: event.currentTarget.value })} />}
    <div class="fbar-row">
      {starChip ? <Chip on={filter.starredOnly} count={starCount} onClick={() => onChange({ ...filter, starredOnly: !filter.starredOnly })}><IconStar size="xs" filled={true} /> {t("starred")}</Chip>
        : <Segmented label={t("show")} value={filter.starredOnly} onChange={(starredOnly: boolean) => onChange({ ...filter, starredOnly })}
        options={[[false, <>{t("all")} <span class="mono">{all}</span></>],
          [true, <><IconStar size="xs" filled={true} /> {t("starred")} <span class="mono">{starCount}</span></>]]} />}
      {(chips.length > 0 || picked.length > 0) && <span class="fbar-sep"></span>}
      {[...picked, ...chips].map(([tag, count]) => <Chip key={tag} on={filter.tags.includes(tag)} count={count}
        onClick={() => toggleTag(tag)}>{tag}</Chip>)}
      {hidden > 0 && <span class="hint">{t("+{n} more, search for them", { n: hidden })}</span>}
      <span class="grow"></span>
      {counts.length > SHOWN_TAGS && <TextField bare className="fbar-find" label={t("find a tag")} placeholder={t("find a tag")}
        value={query} onInput={(event) => setQuery(event.currentTarget.value)} />}
      {isFiltering(filter) && <button type="button" class="btn text small"
        onClick={() => { setQuery(""); onChange(NO_FILTER); }}>{t("clear")}</button>}
    </div>
    {isFiltering(filter) && <div class="hint mono">{t("showing {n} of {count}", { n: shown, count: all })}</div>}
  </div>;
}

// The empty result of a filter, with the way back: ui/empty.js's NoMatch with the filter's words on it.
type FilterNoMatchProps = { filter: Filter; total: number; onClear: () => void; narrowing?: boolean };

export function FilterNoMatch({ filter, total, onClear, narrowing = false }: FilterNoMatchProps): JSX.Element {
  const isStarredOnly = filter.starredOnly && filter.tags.length === 0 && !narrowing;
  const tagged = filter.tags.length > 0
    ? (filter.starredOnly ? t("no image carries {tags} and is starred", { tags: listText(filter.tags) })
      : t("no image carries {tags}", { tags: listText(filter.tags) }))
    : filter.text.trim()
    ? t("nothing matches “{query}”", { query: filter.text.trim() })
    : t("nothing matches the search and picks above");
  return <NoMatch icon={isStarredOnly ? IconStar : IconImage} title={isStarredOnly ? t("nothing starred yet") : t("no image matches")}
    clear={t("clear filters, show all {n}", { n: total })} onClear={onClear}>{isStarredOnly
      ? t("Press the star on an image, or s in the viewer, to find your favorites here.")
      : tagged}</NoMatch>;
}
