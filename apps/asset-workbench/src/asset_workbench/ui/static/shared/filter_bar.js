"use strict";

// Narrowing a list of pictures by star, tag and words: the filter's shape and how it is applied
// (client-side, over the list the page holds; the library asks the server and passes its counts
// in), the bar over the grid, and what the grid shows when the filter hides everything.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Segmented } from "../ui/toggles.js";
import { TextField } from "../ui/fields.js";
import { IconImage, IconStar } from "../ui/icons.js";
import { Chip } from "../ui/chip.js";
import { NoMatch } from "../ui/empty.js";

export function tagsOf(item) {
  return Array.isArray(item.tags) ? item.tags : [];
}

// [name, count] pairs, most used first.
export function tagCounts(items) {
  const counts = new Map();
  for (const item of items) for (const tag of tagsOf(item)) counts.set(tag, (counts.get(tag) || 0) + 1);
  return [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}

export const NO_FILTER = { starredOnly: false, tags: [], text: "" };

export function isFiltering(filter) {
  return filter.starredOnly || filter.tags.length > 0 || filter.text.trim() !== "";
}

// What a search looks through: the prompt, its label, the seed and the tags.
function haystack(item) {
  return [item.prompt, item.label, item.seed, ...tagsOf(item)].filter((x) => x != null).join("\n").toLowerCase();
}

// A picked tag narrows the list: an image must carry every one of them. The
// search text narrows it too: every word typed has to appear somewhere.
export function applyFilter(items, filter) {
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
export function FilterBar({ items, totals, filter, onChange, shown, searchable = false }) {
  const [query, setQuery] = useState("");
  const counts = totals ? totals.tags : tagCounts(items);
  const starCount = totals ? totals.starred : items.filter((i) => i.starred).length;
  const all = totals ? totals.all : items.length;
  const needle = query.trim().toLowerCase();
  // Picked tags stay in view even when the search would hide them.
  const matching = counts.filter(([tag]) => !needle || tag.includes(needle));
  const chips = needle ? matching : counts.slice(0, SHOWN_TAGS);
  const picked = counts.filter(([tag]) => filter.tags.includes(tag) && !chips.some(([t]) => t === tag));
  const hidden = needle ? 0 : counts.length - chips.length;
  const toggleTag = (tag) =>
    onChange({
      ...filter,
      tags: filter.tags.includes(tag) ? filter.tags.filter((t) => t !== tag) : [...filter.tags, tag],
    });

  return html`<div class="fbar" role="group" aria-label="filter by star and tag">
    ${searchable && html`<${TextField} bare type="search" className="fbar-search" label="search prompts, tags and seeds"
      placeholder="search prompts, tags, seeds" value=${filter.text}
      onInput=${(e) => onChange({ ...filter, text: e.currentTarget.value })} />`}
    <div class="fbar-row">
      <${Segmented} label="show" value=${filter.starredOnly} onChange=${(starredOnly) => onChange({ ...filter, starredOnly })}
        options=${[[false, html`all <span class="mono">${all}</span>`],
          [true, html`<${IconStar} size="xs" filled=${true} /> starred <span class="mono">${starCount}</span>`]]} />
      ${(chips.length > 0 || picked.length > 0) && html`<span class="fbar-sep"></span>`}
      ${[...picked, ...chips].map(([tag, count]) => html`<${Chip} key=${tag} on=${filter.tags.includes(tag)} count=${count}
        onClick=${() => toggleTag(tag)}>${tag}<//>`)}
      ${hidden > 0 && html`<span class="hint">+${hidden} more, search for them</span>`}
      <span class="grow"></span>
      ${counts.length > SHOWN_TAGS && html`<${TextField} bare className="fbar-find" label="find a tag" placeholder="find a tag"
        value=${query} onInput=${(e) => setQuery(e.currentTarget.value)} />`}
      ${isFiltering(filter) && html`<button type="button" class="btn text small"
        onClick=${() => { setQuery(""); onChange(NO_FILTER); }}>clear</button>`}
    </div>
    ${isFiltering(filter) && html`<div class="hint mono">showing ${shown} of ${all}</div>`}
  </div>`;
}

// The empty result of a filter, with the way back: ui/empty.js's NoMatch with the filter's words on it.
export function FilterNoMatch({ filter, total, onClear, narrowing = false }) {
  const starred = filter.starredOnly && filter.tags.length === 0 && !narrowing;
  const tagged = filter.tags.length > 0
    ? "no image carries " + filter.tags.join(" and ") + (filter.starredOnly ? " and is starred" : "")
    : filter.text.trim()
    ? `nothing matches “${filter.text.trim()}”`
    : "nothing matches the search and picks above";
  return html`<${NoMatch} icon=${starred ? IconStar : IconImage} title=${starred ? "nothing starred yet" : "no image matches"}
    clear=${`clear filters, show all ${total}`} onClear=${onClear}>${starred
      ? "Press the star on an image, or s in the viewer, to find your favorites here."
      : tagged}<//>`;
}
