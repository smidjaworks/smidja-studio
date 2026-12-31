// The assets place's search (assets canvas 2026-10-31, U4): one box of chips over the search
// grammar (catalog/library_query.py, read and written by assets_search_model.ts), the terms it
// offers as they are typed (keys, then values with their counts, from the server's facets), a
// *filters* panel that ticks terms by hand (assets_filters.tsx), and *saved* (the collections, and
// saving this search); under them, what of the search could not be read (search_problems.tsx). The text is the one truth: every control here reads its terms from it and
// writes them back into it, so a search typed by hand, picked from a panel or pasted from a link
// reads the same.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { QueryInput } from "../ui/query_input.js";
import { Chip } from "../ui/chip.js";
import { MenuButton } from "../ui/menus.js";
import { NameDialog } from "./name_dialog.js";
import { RemoveDialog } from "./remove_dialog.js";
import { IconSliders } from "../ui/icons.js";
import { t } from "../lib/i18n.js";
import { FiltersPanel } from "./assets_filters.js";
import { SearchProblems } from "./search_problems.js";
import type { SearchProblem } from "./search_problems.js";
import { SEARCH_KEYS, filterCount, offers, valueText } from "./assets_search_model.js";
import type { SearchFacets } from "./assets_search_model.js";

export { countText, runTitle, term, valuesOf, withValues } from "./assets_search_model.js";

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
  // The search the filters count in (what is shown, the state picked too), and what of `value` could not be read.
  scope?: string; problems?: ReadonlyArray<SearchProblem>;
};

// The search box with its filters and saved searches. `facets` are the server's counts;
// `collections` [{id, name, query, count}]; `onSave(name)` keeps the typed search (true once kept).
export function AssetsSearch({ value, onChange, facets, tabNames = {}, collections = [], onSave, onRemove, scope = "", problems = [] }: AssetsSearchProps): JSX.Element {
  const [isPanelOpen, setPanelOpen] = useState(false);
  const [isNaming, setNaming] = useState(false);
  const [removing, setRemoving] = useState<SavedSearch | null>(null);
  // Nothing is said of the word being typed: it is not finished.
  const [typing, setTyping] = useState("");
  const unread = problems.filter((problem) => problem.term !== typing && value.includes(problem.term));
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
  return <><div class="assets-search">
    <div class="assets-search-box">
      <QueryInput label={t("search the assets")} value={value} onChange={onChange} keys={SEARCH_KEYS}
        suggestions={offers(facets, tabNames)} unread={unread.map((problem) => problem.term)} onTyping={setTyping} valueText={valueText(tabNames)}
        placeholder={t("search, or tag:fox pipeline:flux seed:40..60 date:week")} />
    </div>
    <Chip className="assets-filters-btn" expanded={isPanelOpen} count={count || undefined}
      title={t("add a filter by hand")} onClick={() => setPanelOpen(!isPanelOpen)}><IconSliders size="sm" /> {t("filters")}</Chip>
    <MenuButton caret label={t("saved")} title={t("saved searches")} items={savedItems(collections, typed)} onPick={pickSaved} />
    {isPanelOpen && <FiltersPanel value={value} onChange={onChange} scope={scope} tabNames={tabNames} onClose={() => setPanelOpen(false)} />}
    {isNaming && <NameDialog title={t("save this search")} label={t("name")} yes={t("save")}
      onYes={(name: string) => onSave(name)} onClose={() => setNaming(false)} />}
    {removing && <RemoveDialog what={t("the saved search “{name}”", { name: removing.name })} kind={t("saved search")}
      stays={t("Only its name goes: what it finds stays, and it can be typed again.")}
      onConfirm={() => onRemove(removing)} onClose={() => setRemoving(null)} />}
  </div>
  {unread.length > 0 && <SearchProblems problems={unread} value={value} onChange={onChange} />}</>;
}
