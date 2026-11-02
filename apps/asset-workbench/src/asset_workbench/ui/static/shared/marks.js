"use strict";

// Stars, tags and selection on a list of pictures as one system: `useMarked` holds a list's
// filter and selection and the calls that change them; `Marks` draws the filter bar
// (shared/filter_bar.js) and `MarksBulk` the bulk bar over the selection (on
// shared/selection_bar.js); a tile's own marks are `TagChips` and `PickTick`. The star button
// is shared/star_button.js, the tag box shared/tag_editor.js.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { MenuButton } from "../ui/menus.js";
import { TextField } from "../ui/fields.js";
import { IconArrowRight, IconCheck, IconChecklist, IconChevronDown, IconColumns, IconCompass, IconFilm, IconStar, IconWand } from "../ui/icons.js";
import { t } from "../lib/i18n.js";
import { indexById, toggled } from "../lib/collections.js";
import { FilterBar, NO_FILTER, applyFilter, tagsOf } from "./filter_bar.js";
import { RemoveSelected, SelectionBar } from "./selection_bar.js";

// The first two tags, then "+N".
export function TagChips({ tags }) {
  if (!tags || tags.length === 0) return null;
  const more = tags.length - 2;
  return html`<div class="tag-row">
    ${tags.slice(0, 2).map((tag) => html`<span class="tag-chip" key=${tag}>${tag}</span>`)}
    ${more > 0 && html`<span class="tag-chip mono">+${more}</span>`}
  </div>`;
}

// The selection bar of renders and library pictures. One row in groups: the count (its x clears the selection), keep (un-keep once all are kept) / star, the tag box, then export, a "more" menu for the rarer
// actions (edit with a pipeline, change the view of one, make moves of one, add to the catalog, compare), the one forward step, "build sprites", and last, after a
// line, the red "remove N…" every selection bar ends with (RemoveSelected).
export function BulkBar({ count, tags, allStarred, onStar, onTag, onUntag, onClear, onBuild, onCatalog, onRotate, onMoves, onEdit, onExport, onKeep, allKept, onCompare, onDelete }) {
  const [draft, setDraft] = useState("");
  const [untagging, setUntagging] = useState(false);
  const more = [
    onEdit && { id: "edit", label: t("edit with a pipeline…"), icon: html`<${IconWand} size="md" />`,
      desc: t("an instruction for each picture, through a pipeline that takes one") },
    onRotate && count === 1 && { id: "rotate", label: t("change view…"), icon: html`<${IconCompass} size="md" />` },
    onMoves && count === 1 && { id: "moves", label: t("make moves…"), icon: html`<${IconFilm} size="md" />` },
    onCatalog && { id: "catalog", label: t("add to the catalog…"), icon: html`<${IconChecklist} size="md" />` },
    onCompare && count >= 2 && {
      id: "compare", label: t("compare {n}", { n: count }), icon: html`<${IconColumns} size="md" />`, disabled: count > 4,
      desc: count > 4 ? t("compare takes 2 to 4 renders") : t("see them side by side"),
    },
  ].filter(Boolean);
  const pickMore = (id) => ({ edit: onEdit, rotate: onRotate, moves: onMoves, catalog: onCatalog, compare: onCompare })[id]();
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

// Swap in the items a mark call returned, keeping the list's order.
export function merged(list, items) {
  const byId = indexById(items);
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
  const toggleSelected = (id) => setSelected((set) => toggled(set, id));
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

export function MarksBulk({ marked, onBuild, onCatalog, onRotate, onMoves, onEdit, onExport, onKeep, allKept, onCompare, onDelete }) {
  if (marked.selected.size === 0) return null;
  return html`<${BulkBar} ...${marked.bulk}
    onCompare=${onCompare ? () => onCompare(marked.bulk.items) : undefined}
    onBuild=${onBuild ? () => onBuild(marked.bulk.items) : undefined}
    onCatalog=${onCatalog ? () => onCatalog(marked.bulk.items) : undefined}
    onRotate=${onRotate ? () => onRotate(marked.bulk.items[0]) : undefined}
    onMoves=${onMoves ? () => onMoves(marked.bulk.items[0]) : undefined}
    onEdit=${onEdit ? () => onEdit(marked.bulk.items) : undefined}
    onExport=${onExport ? () => onExport(marked.bulk.items) : undefined}
    onKeep=${onKeep ? () => onKeep(marked.bulk.items) : undefined}
    allKept=${allKept}
    onDelete=${onDelete ? () => onDelete(marked.bulk.items) : undefined} />`;
}

// A tile's selection tick.
export function PickTick({ on, onClick }) {
  return html`<button type="button" class=${"sel-box" + (on ? " on" : "")} aria-pressed=${on}
    aria-label=${on ? "deselect" : "select for bulk marks"}
    onClick=${(e) => { e.stopPropagation(); onClick(); }}>
    ${on && html`<${IconCheck} size="xs" />`}</button>`;
}
