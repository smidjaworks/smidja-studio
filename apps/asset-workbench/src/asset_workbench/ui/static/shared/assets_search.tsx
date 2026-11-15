// The assets place's search (assets canvas 2026-10-31, U4): one box of chips over the search
// grammar (catalog/library_query.py, read and written by assets_search_model.ts), the terms it
// offers as they are typed (keys, then values with their counts, from the server's facets), a
// *filters* panel that adds and takes away terms by hand, and *saved* (the collections, and
// saving this search). The text is the one truth: every control here reads its terms from it and
// writes them back into it, so a search typed by hand, picked from a panel or pasted from a link
// reads the same.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { QueryInput } from "../ui/query_input.js";
import { Chip } from "../ui/chip.js";
import { Drawer } from "../ui/drawer.js";
import { MenuButton } from "../ui/menus.js";
import { NameDialog } from "./name_dialog.js";
import { RemoveDialog } from "./remove_dialog.js";
import { IconSliders } from "../ui/icons.js";
import { runLabel } from "./gallery_scope_model.js";
import { t } from "../lib/i18n.js";
import { SEARCH_KEYS, filterCount, offers, projectPairs, term, termsOf, toggled } from "./assets_search_model.js";
import type { SearchFacets } from "./assets_search_model.js";

export {
  SEARCH_KEYS, countText, filterCount, runTitle, term, termsOf, toggled, valuesOf, withValues,
} from "./assets_search_model.js";

type FiltersPanelProps = {
  value: string; onChange: (value: string) => void; facets: SearchFacets; tabNames: Record<string, string>; onClose: () => void;
};

type ChipMaker = (raw: string, label: ComponentChildren, count?: number | null) => JSX.Element;

// One kind of filter: its title over its chips, left out when it has none.
function FilterSection({ title, chips }: { title: string; chips: JSX.Element[] }): JSX.Element | null {
  return chips.length > 0 ? <div class="assets-filter">
    <div class="cap">{title}</div><div class="tag-row">{chips}</div></div> : null;
}

// The marks, dates, sizes and uses every search can filter by.
function FixedSections({ chip, facets }: { chip: ChipMaker; facets: SearchFacets }): JSX.Element {
  return <>
    <FilterSection title={t("marks")} chips={[
      chip("starred:yes", t("starred"), facets.matched ? facets.matched.starred : undefined),
      chip("busy:yes", t("busy background")),
      chip("imported:yes", t("from disk"), facets.imported || undefined),
      chip("missing:yes", t("file missing"), facets.missing || undefined),
    ]} />
    <FilterSection title={t("date")} chips={[chip("date:today", t("today")), chip("date:yesterday", t("yesterday")), chip("date:week", t("this week"))]} />
    <FilterSection title={t("size")} chips={[chip("size:square", t("square")), chip("size:tall", t("tall")), chip("size:wide", t("wide")),
      chip("size:>=1024", t("1024 px or more"))]} />
    <FilterSection title={t("used")} chips={[chip("used:catalog", t("in the catalog")), chip("used:level", t("in a level")), chip("used:board", t("on a board")),
      chip("used:frameset", t("in a frame set")), chip("used:none", t("unused"))]} />
  </>;
}

// The filters panel: each kind of filter as a row of chips that add or take away a term.
// Tags are offered twice: as a tag, and as "not" the tag.
function FiltersPanel({ value, onChange, facets, tabNames, onClose }: FiltersPanelProps): JSX.Element {
  const isOn = (raw: string) => termsOf(value).some((found) => found.raw === raw);
  const chip: ChipMaker = (raw, label, count) => <Chip key={raw} on={isOn(raw)} count={count ?? undefined}
    onClick={() => onChange(toggled(value, raw))}>{label}</Chip>;
  const tags = facets.tags || [];
  return <Drawer className="assets-filters" label={t("filters")} title={t("filters")}
      hint={t("each one is a term in the search")} onClose={onClose}>
    <FilterSection title={t("project")} chips={projectPairs(facets).map(([name, count]) => chip(term("project", name), name, count))} />
    <FilterSection title={t("generate tab")} chips={(facets.tabs || []).map(([id, count]) => chip(term("tab", id), tabNames[id] || t("tab {id}", { id }), count))} />
    <FilterSection title={t("run")} chips={(facets.runs || []).slice(0, 12).map(([run, , count]) => chip(term("run", run), runLabel(run), count))} />
    <FilterSection title={t("pipeline")} chips={(facets.pipelines || []).map(([name, count]) => chip(term("pipeline", name), name, count))} />
    <FilterSection title={t("tags")} chips={tags.map(([tag, count]) => chip(term("tag", tag), tag, count))} />
    <FilterSection title={t("not tags")} chips={tags.map(([tag]) => chip("-" + term("tag", tag), t("not {tag}", { tag })))} />
    <FixedSections chip={chip} facets={facets} />
  </Drawer>;
}

// A saved search, as the collections list it.
export type SavedSearch = { id: string; name: string; query: string; count?: number | null };

// The saved menu: each collection (on when it is the typed search), then save and remove.
function savedItems(collections: ReadonlyArray<SavedSearch>, typed: string): MenuItem[] {
  return [
    ...collections.map((saved) => ({ id: "c:" + saved.id, label: saved.name,
      desc: [saved.count, saved.query].filter((part) => part != null && part !== "").join(" · "), on: saved.query === typed })),
    ...(collections.length ? ["divider" as const] : []),
    { id: "save", label: t("save this search…"), disabled: typed === "" || collections.some((saved) => saved.query === typed) },
    ...(collections.length ? [{ id: "remove", label: t("remove a saved search…"), disabled: !collections.some((saved) => saved.query === typed) }] : []),
  ];
}

type AssetsSearchProps = {
  value: string; onChange: (value: string) => void; facets: SearchFacets; tabNames?: Record<string, string>;
  collections?: ReadonlyArray<SavedSearch>; onSave: (name: string) => unknown; onRemove: (saved: SavedSearch) => unknown;
};

// The search box with its filters and saved searches. `facets` are the server's counts;
// `collections` [{id, name, query, count}]; `onSave(name)` keeps the typed search (true once kept).
export function AssetsSearch({ value, onChange, facets, tabNames = {}, collections = [], onSave, onRemove }: AssetsSearchProps): JSX.Element {
  const [isPanelOpen, setPanelOpen] = useState(false);
  const [isNaming, setNaming] = useState(false);
  const [removing, setRemoving] = useState<SavedSearch | null>(null);
  const typed = value.trim();
  const count = filterCount(value);
  const pickSaved = (id: string) => {
    if (id === "save") setNaming(true);
    else if (id === "remove") setRemoving(collections.find((saved) => saved.query === typed) || null);
    else {
      const found = collections.find((saved) => "c:" + saved.id === id);
      if (found) onChange(found.query === typed ? "" : found.query);
    }
  };
  return <div class="assets-search">
    <div class="assets-search-box">
      <QueryInput label={t("search the assets")} value={value} onChange={onChange} keys={SEARCH_KEYS}
        suggestions={offers(facets, tabNames)}
        placeholder={t("search, or tag:fox pipeline:flux seed:40..60 date:week")} />
    </div>
    <Chip className="assets-filters-btn" expanded={isPanelOpen} count={count || undefined}
      title={t("add a filter by hand")} onClick={() => setPanelOpen(!isPanelOpen)}><IconSliders size="sm" /> {t("filters")}</Chip>
    <MenuButton caret label={t("saved")} title={t("saved searches")} items={savedItems(collections, typed)} onPick={pickSaved} />
    {isPanelOpen && <FiltersPanel value={value} onChange={onChange} facets={facets} tabNames={tabNames}
      onClose={() => setPanelOpen(false)} />}
    {isNaming && <NameDialog title={t("save this search")} label={t("name")} yes={t("save")}
      onYes={(name: string) => onSave(name)} onClose={() => setNaming(false)} />}
    {removing && <RemoveDialog what={t("the saved search “{name}”", { name: removing.name })} kind={t("saved search")}
      stays={t("Only its name goes: what it finds stays, and it can be typed again.")}
      onConfirm={() => onRemove(removing)} onClose={() => setRemoving(null)} />}
  </div>;
}
