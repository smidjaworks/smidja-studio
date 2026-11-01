"use strict";

// Stars and tags on images: the star button, the tag editor the lightbox uses,
// and the filter and bulk bars the gallery puts over a grid of renders or of the
// library. Filtering is client-side over the list the page already holds; the library, whose
// list comes a page at a time, asks the server and passes its counts in.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Segmented } from "../ui/toggles.js";
import { MenuButton } from "../ui/menus.js";
import { TextField } from "../ui/fields.js";
import { ICON, IconArrowRight, IconCheck, IconChecklist, IconChevronDown, IconColumns, IconCompass, IconImage, IconSparkles, IconStar, IconWand, IconX } from "../ui/icons.js";
import { Chip, TagChip } from "../ui/chip.js";
import { NoMatch as Hidden } from "../ui/empty.js";
import { useAction } from "../ui/action.js";
import { t, tn } from "../lib/i18n.js";
import * as api from "../lib/api.js";
import { offeredTags, useVocabulary } from "./tag_vocab.js";

export const MAX_TAGS = 12;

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

// The star of one picture. Over a thumbnail it is the round button that shows on hover; `inline`
// puts it in a row of actions, always shown, and lets the click reach the row; `readOnly` only marks a starred one (an empty space of
// the same width when not starred, so a list stays lined up). `label` names what is starred.
export function StarButton({ on, onClick, size = "md", inline = false, readOnly = false, label = "this image" }) {
  if (readOnly) {
    return on
      ? html`<span class="star-mark" role="img" aria-label="starred" title="starred"><${IconStar} size=${size} filled=${true} /></span>`
      : html`<span class="star-mark" style=${{ width: (ICON[size] || size) + "px" }}></span>`;
  }
  return html`<button type="button" class=${"star-btn" + (inline ? " inline" : "") + (on ? " on" : "")} aria-pressed=${on}
    aria-label=${(on ? "unstar " : "star ") + label}
    title=${on ? "starred" : "star"}
    onClick=${(e) => { if (!inline) e.stopPropagation(); onClick(); }}>
    <${IconStar} size=${size} filled=${on} />
  </button>`;
}

// The first two tags, then "+N".
export function TagChips({ tags }) {
  if (!tags || tags.length === 0) return null;
  const more = tags.length - 2;
  return html`<div class="tag-row">
    ${tags.slice(0, 2).map((tag) => html`<span class="tag-chip" key=${tag}>${tag}</span>`)}
    ${more > 0 && html`<span class="tag-chip mono">+${more}</span>`}
  </div>`;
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

// The empty result of a filter, with the way back.
export function NoMatch({ filter, total, onClear, narrowing = false }) {
  const starred = filter.starredOnly && filter.tags.length === 0 && !narrowing;
  const tagged = filter.tags.length > 0
    ? "no image carries " + filter.tags.join(" and ") + (filter.starredOnly ? " and is starred" : "")
    : filter.text.trim()
    ? `nothing matches “${filter.text.trim()}”`
    : "nothing matches the search and picks above";
  return html`<${Hidden} icon=${starred ? IconStar : IconImage} title=${starred ? "nothing starred yet" : "no image matches"}
    clear=${`clear filters, show all ${total}`} onClear=${onClear}>${starred
      ? "Press the star on an image, or s in the viewer, to find your favorites here."
      : tagged}<//>`;
}

// Adds a tag on Enter or comma. It offers the open game's tags (shared/tag_vocab.js), then
// `suggestions` (tags the caller knows of); a tag typed under an old spelling is added as the
// tag kept for it. `suggest` (`{render_id}` or `{library_id}`, a picture) adds *suggest tags*:
// the describe model looks at it and its tags come back as rows to add from (TagSuggestions).
// `onAddAll(tags)` adds several at once (else `onAdd` is called for each).
export function TagEditor({ tags, suggestions = [], onAdd, onAddAll = null, onRemove, inputRef, suggest = null }) {
  const [draft, setDraft] = useState("");
  const [suggested, setSuggested] = useState(null);
  const vocabulary = useVocabulary();
  const aliases = (vocabulary && vocabulary.aliases) || {};
  const full = tags.length >= MAX_TAGS;
  const add = (name) => {
    const typed = name.trim().toLowerCase();
    const text = aliases[typed] || typed;
    if (!text || tags.includes(text) || full) return;
    onAdd(text);
    setDraft("");
  };
  const addAll = (list) => {
    const room = list.filter((tag) => !tags.includes(tag)).slice(0, MAX_TAGS - tags.length);
    if (!room.length) return;
    if (onAddAll) onAddAll(room);
    else room.forEach(onAdd);
  };
  const needle = draft.trim().toLowerCase();
  const keptAs = needle && aliases[needle];
  const offered = offeredTags(vocabulary, suggestions).filter((s) => !tags.includes(s) && s.includes(needle)).slice(0, 8);
  return html`<div class="tagedit">
    <div class="lbx-block-head"><span class="lbx-label">${t("tags")}</span><span class="grow"></span>
      <span class="hint mono">${t("{n} of {max}", { n: tags.length, max: MAX_TAGS })}</span></div>
    ${tags.length > 0 && html`<div class="tag-row">
      ${tags.map((tag) => html`<${TagChip} key=${tag} tag=${tag} onRemove=${() => onRemove(tag)} />`)}
    </div>`}
    <${TextField} bare inputRef=${inputRef} className="tagedit-input" label=${t("add a tag")}
      placeholder=${full ? t("tag limit reached") : t("add a tag, press Enter")} disabled=${full}
      value=${draft} maxLength="24" onInput=${(e) => setDraft(e.currentTarget.value)}
      onKeyDown=${(e) => {
        if (e.key === "Enter" || e.key === ",") { e.preventDefault(); add(draft); }
        else if (e.key === "Backspace" && draft === "" && tags.length > 0) onRemove(tags[tags.length - 1]);
      }} />
    ${keptAs && html`<div class="tag-row sug"><span class="hint">${t("{typed} is written {tag} in this game", { typed: needle, tag: keptAs })}</span></div>`}
    ${offered.length > 0 && !(suggested && !needle) && html`<div class="tag-row sug">
      <span class="hint">${t("this game's tags")}</span>
      ${offered.map((s) => html`<button type="button" class="tag-chip pick" key=${s} onClick=${() => add(s)}>+ ${s}</button>`)}
    </div>`}
    ${suggest && html`<${TagSuggestions} picture=${suggest} tags=${tags} full=${full} answer=${suggested}
      onAnswer=${setSuggested} onAdd=${add} onAddAll=${addAll} />`}
  </div>`;
}

// Describe suggests tags (tags canvas 2026-10-31, board 9): *suggest tags* asks the describe model
// about `picture` with the game's tags in the question; the answer comes as the game's tags it
// named (*add the N from the list*), the words it said another way and the tag each is kept as,
// and the tags new to the game. Nothing is added without a click.
export function TagSuggestions({ picture, tags, full, answer, onAnswer, onAdd, onAddAll }) {
  const { busy, run } = useAction();
  const ask = () => run(() => api.tags.suggest(picture), { onDone: onAnswer });
  const listed = answer ? answer.listed.filter((tag) => !tags.includes(tag)) : [];
  const fresh = answer ? answer.new.filter((tag) => !tags.includes(tag)) : [];
  const room = Math.max(0, MAX_TAGS - tags.length);
  return html`
    ${answer && listed.length > 0 && html`<div class="tag-row sug">
      <span class="hint">${t("suggested from this game's tags")}</span>
      ${listed.map((tag) => html`<button type="button" class="tag-chip pick" key=${tag} disabled=${full} onClick=${() => onAdd(tag)}>+ ${tag}</button>`)}
    </div>`}
    ${answer && answer.said_as.length > 0 && html`<div class="tag-row sug"><span class="hint">${t("said as {words}: kept as {tags}", {
      words: answer.said_as.map((s) => s.word), tags: answer.said_as.map((s) => s.tag) })}</span></div>`}
    ${answer && fresh.length > 0 && html`<div class="tag-row sug">
      <span class="hint">${t("new to this game")}</span>
      ${fresh.map((tag) => html`<button type="button" class="tag-chip pick" key=${tag} disabled=${full} onClick=${() => onAdd(tag)}>+ ${tag}</button>`)}
    </div>`}
    ${answer && !listed.length && !fresh.length && html`<div class="tag-row sug"><span class="hint">${t("nothing more to suggest")}</span></div>`}
    <div class="tagedit-suggest">
      <button type="button" class="btn tonal small" disabled=${busy} onClick=${ask}>
        <${IconSparkles} size="sm" /> ${busy ? t("suggesting…") : t("suggest tags")}</button>
      ${listed.length > 0 && room > 0 && html`<button type="button" class="btn text small" onClick=${() => onAddAll(listed)}>
        ${tn(Math.min(room, listed.length), "add the {n} from the list", "add the {n} from the list")}</button>`}
    </div>`;
}

// The bar a selection brings up: floats over the grid, docked above the key hints, so no tile
// moves. The count (its x clears the selection), then the caller's actions in one row; `under`
// goes beneath that row. `label` names what is selected ("selected images").
export function SelectionBar({ count, label, onClear, under = null, children }) {
  return html`<div class="bulk" role="group" aria-label=${label}>
    <div class="bulk-row">
      <span class="bulk-count">${count} selected
        <button type="button" class="icon-btn" aria-label="clear selection" title="clear selection (esc)"
          onClick=${onClear}><${IconX} size="sm" /></button></span>
      ${children}
    </div>
    ${under}
  </div>`;
}

// The selection bar of renders and library pictures. One row in groups: the count (its x clears the selection), keep (un-keep once all are kept) / star, the tag box, then export, a "more" menu for the rarer
// actions (edit with a pipeline, change the view of one, add to the catalog, compare), the one forward step, "build sprites", and last, after a
// line, the red "remove N…" every selection bar ends with (RemoveSelected).
export function BulkBar({ count, tags, allStarred, onStar, onTag, onUntag, onClear, onBuild, onCatalog, onRotate, onEdit, onExport, onKeep, allKept, onCompare, onDelete }) {
  const [draft, setDraft] = useState("");
  const [untagging, setUntagging] = useState(false);
  const more = [
    onEdit && { id: "edit", label: t("edit with a pipeline…"), icon: html`<${IconWand} size="md" />`,
      desc: t("an instruction for each picture, through a pipeline that takes one") },
    onRotate && count === 1 && { id: "rotate", label: t("change view…"), icon: html`<${IconCompass} size="md" />` },
    onCatalog && { id: "catalog", label: t("add to the catalog…"), icon: html`<${IconChecklist} size="md" />` },
    onCompare && count >= 2 && {
      id: "compare", label: t("compare {n}", { n: count }), icon: html`<${IconColumns} size="md" />`, disabled: count > 4,
      desc: count > 4 ? t("compare takes 2 to 4 renders") : t("see them side by side"),
    },
  ].filter(Boolean);
  const pickMore = (id) => ({ edit: onEdit, rotate: onRotate, catalog: onCatalog, compare: onCompare })[id]();
  const untag = untagging && tags.length > 0 && html`<div class="tag-row">
      ${tags.map((tag) => html`<button type="button" class="tag-chip pick" key=${tag}
        onClick=${() => onUntag(tag)}>remove ${tag}</button>`)}
    </div>`;
  return html`<${SelectionBar} count=${count} label="selected images" onClear=${onClear} under=${untag}>
      <span class="bulk-group">
        ${onKeep && html`<button type="button" class="btn tonal small" onClick=${onKeep}
          title=${allKept ? "take the selected renders out of the kept" : "keep the selected renders"}>
          <${IconCheck} size="sm" /> ${allKept ? "un-keep" : "keep"}</button>`}
        <button type="button" class="btn tonal small" onClick=${onStar}>
          <${IconStar} size="sm" filled=${allStarred} /> ${allStarred ? "unstar" : "star"}</button>
      </span>
      <span class="bulk-tag">
        <${TextField} bare className="tagedit-input bulk-input" label=${"tag " + count + " images"} placeholder="add a tag…"
          value=${draft} maxLength="24" onInput=${(e) => setDraft(e.currentTarget.value)}
          onKeyDown=${(e) => {
            if ((e.key === "Enter" || e.key === ",") && draft.trim()) {
              e.preventDefault(); onTag(draft); setDraft("");
            }
          }} />
        <button type="button" class="btn text small" disabled=${tags.length === 0}
          aria-expanded=${untagging} onClick=${() => setUntagging(!untagging)}>untag <${IconChevronDown} size="sm" /></button>
      </span>
      <span class="grow"></span>
      ${onExport && html`<button type="button" class="btn tonal small" onClick=${onExport}>export ${count}…</button>`}
      ${more.length > 0 && html`<${MenuButton} label=${html`more <${IconChevronDown} size="sm" />`} title="more actions" items=${more} onPick=${pickMore} />`}
      ${onBuild && html`<button type="button" class="btn filled small bulk-build" onClick=${onBuild}>
        build sprites <${IconArrowRight} size="sm" /></button>`}
      ${onDelete && html`<${RemoveSelected} count=${count} onClick=${onDelete} />`}
  <//>`;
}

// The last thing in every selection bar (canvas 2026-10-23, 4A): a line, then a red
// "remove N…" that asks before anything goes.
export function RemoveSelected({ count, onClick }) {
  return html`<span class="bulk-rule" aria-hidden="true"></span>
    <button type="button" class="btn text danger small" onClick=${onClick}>remove ${count}…</button>`;
}

// Swap in the items a mark call returned, keeping the list's order.
export function merged(list, items) {
  const byId = new Map(items.map((item) => [item.id, item]));
  return list.map((entry) => (byId.has(entry.id) ? { ...entry, ...pickMarks(byId.get(entry.id)) } : entry));
}

export function pickMarks(item) {
  return { starred: item.starred, tags: item.tags };
}

// One list of marked images: its filter, its selection and the calls that change them. A page
// that sends the filter to the server holds it itself and passes `[filter, setFilter]` in.
export function useMarked(list, setList, mark, showBanner, held = null) {
  const own = useState(NO_FILTER);
  const [filter, setFilter] = held || own;
  const [selected, setSelected] = useState(() => new Set());

  const apply = (ids, change) =>
    mark(ids, change)
      .then((r) => setList((current) => merged(current, r.items)))
      .catch((e) => showBanner.error(e));

  const shown = applyFilter(list, filter);
  const chosen = list.filter((item) => selected.has(item.id));
  const toggleSelected = (id) =>
    setSelected((set) => {
      const copy = new Set(set);
      copy.has(id) ? copy.delete(id) : copy.add(id);
      return copy;
    });
  // Shift-click: every id between the last one clicked and this one joins the selection.
  const selectMany = (ids) => setSelected((set) => new Set([...set, ...ids]));
  // Items that are gone (deleted, removed) leave the selection too.
  const deselect = (ids) => setSelected((set) => new Set([...set].filter((id) => !ids.includes(id))));
  const bulk = {
    items: chosen,
    count: chosen.length,
    tags: [...new Set(chosen.flatMap(tagsOf))],
    allStarred: chosen.length > 0 && chosen.every((item) => item.starred),
    onStar: () => apply(chosen.map((i) => i.id), { starred: !chosen.every((i) => i.starred) }),
    onTag: (tag) => apply(chosen.map((i) => i.id), { add_tags: [tag] }),
    onUntag: (tag) => apply(chosen.map((i) => i.id), { remove_tags: [tag] }),
    onClear: () => setSelected(new Set()),
  };
  return { filter, setFilter, shown, selected, toggleSelected, selectMany, deselect, bulk, apply };
}

// `onBuild`, when given, adds "build sprites" to the bulk bar and is called with
// the selected items (the gallery passes it; the library's entries are not renders).
// `onExport` does the same for "export" (the stage opens its export dialog), and `onCompare`
// for "compare", offered while 2 to 4 are selected. `searchable` turns on the search box.
// `bulk={false}` leaves the selection bar out, for a page that draws it elsewhere with
// `MarksBulk` (the gallery and library dock it above their key hints, over the grid).
// `onDelete` adds the bar's "remove N…".
// `totals` and `shown` are the server's counts, for a list held a page at a time (see FilterBar).
export function Marks({ marked, items, totals, shown, onBuild, onExport, onKeep, onDelete, searchable, bulk = true }) {
  return html`${(totals ? totals.all : items.length) > 0 && html`<${FilterBar} items=${items} totals=${totals}
      filter=${marked.filter} onChange=${marked.setFilter} shown=${shown ?? marked.shown.length} searchable=${searchable} />`}
    ${bulk && html`<${MarksBulk} marked=${marked} onBuild=${onBuild} onExport=${onExport}
      onKeep=${onKeep} onDelete=${onDelete} />`}`;
}

export function MarksBulk({ marked, onBuild, onCatalog, onRotate, onEdit, onExport, onKeep, allKept, onCompare, onDelete }) {
  if (marked.selected.size === 0) return null;
  return html`<${BulkBar} ...${marked.bulk}
    onCompare=${onCompare ? () => onCompare(marked.bulk.items) : undefined}
    onBuild=${onBuild ? () => onBuild(marked.bulk.items) : undefined}
    onCatalog=${onCatalog ? () => onCatalog(marked.bulk.items) : undefined}
    onRotate=${onRotate ? () => onRotate(marked.bulk.items[0]) : undefined}
    onEdit=${onEdit ? () => onEdit(marked.bulk.items) : undefined}
    onExport=${onExport ? () => onExport(marked.bulk.items) : undefined}
    onKeep=${onKeep ? () => onKeep(marked.bulk.items) : undefined}
    allKept=${allKept}
    onDelete=${onDelete ? () => onDelete(marked.bulk.items) : undefined} />`;
}

export function PickTick({ on, onClick }) {
  return html`<button type="button" class=${"sel-box" + (on ? " on" : "")} aria-pressed=${on}
    aria-label=${on ? "deselect" : "select for bulk marks"}
    onClick=${(e) => { e.stopPropagation(); onClick(); }}>
    ${on && html`<${IconCheck} size="xs" />`}</button>`;
}
