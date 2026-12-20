// Stars, tags and selection on a list of pictures as one system: `useMarked` holds a list's
// filter and selection and the calls that change them; `Marks` draws the filter bar
// (shared/filter_bar.tsx) and `MarksBulk` the bulk bar over the selection
// (shared/bulk_bar.tsx); a tile's own marks are `TagChips` and `PickTick`. The star button
// is shared/star_button.tsx, the tag box shared/tag_editor.tsx.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { IconCheck } from "../ui/icons.js";
import { t } from "../lib/i18n.js";
import { indexById, toggled } from "../lib/collections.js";
import { classes } from "../lib/format.js";
import { useBanner } from "../ui/banner.js";
import type { Toaster } from "../ui/banner.js";
import { FilterBar, NO_FILTER, applyFilter, tagsOf } from "./filter_bar.js";
import type { Filter, FilterItem, TagCount } from "./filter_bar.js";
import { BulkBar } from "./bulk_bar.js";
import type { ExportWay } from "./exportdialog.js";
import { editPicture, makeItems, runMake } from "./make_list.js";
import type { MakeContext, MakeSubject } from "./make_list.js";

export { BulkBar } from "./bulk_bar.js";

// A picture that can be starred, tagged and selected.
export type MarkedItem = FilterItem & { id: string; starred?: boolean | null; tags?: string[] | null };
// A change of marks: the star, tags added or removed.
export type MarkChange = { starred?: boolean; add_tags?: string[]; remove_tags?: string[] };
// The call that changes marks on the server; it answers the items as they are now.
export type MarkCall = (ids: string[], change: MarkChange) => Promise<{ items: ReadonlyArray<MarkedItem> }>;
// How a list is set again once marks change (a page's list setter).
export type ListSetter<T> = (update: (current: T[] | null) => T[] | null) => void;

type TagChipsProps = { tags?: ReadonlyArray<string> | null };

// The first two tags, then "+N".
export function TagChips({ tags }: TagChipsProps): JSX.Element | null {
  if (!tags || tags.length === 0) return null;
  const more = tags.length - 2;
  return <div class="tag-row">
    {tags.slice(0, 2).map((tag) => <span class="tag-chip" key={tag}>{tag}</span>)}
    {more > 0 && <span class="tag-chip mono">+{more}</span>}
  </div>;
}

type KeepButtonProps = { isKept: boolean; onKeep: () => void; label?: string; small?: boolean };

// Keep, or *kept ✓* once kept (a toggle): a viewer's foot, a compare column, the assets pane.
// `label` is the word while not kept.
export function KeepButton({ isKept, onKeep, label, small = false }: KeepButtonProps): JSX.Element {
  return <button type="button" class={classes("btn", small && "small", isKept ? "tonal on" : "filled")} aria-pressed={isKept}
    onClick={onKeep}>{isKept ? <><IconCheck size="sm" /> {t("kept")}</> : label || t("keep")}</button>;
}

// Swap in the items a mark call returned, keeping the list's order.
export function merged<T extends { id: string }>(list: ReadonlyArray<T>, items: ReadonlyArray<MarkedItem>): T[] {
  const byId = indexById(items);
  return list.map((entry) => {
    const changed = byId.get(entry.id);
    return changed ? { ...entry, ...pickMarks(changed) } : entry;
  });
}

export function pickMarks(item: Pick<MarkedItem, "starred" | "tags">) {
  return { starred: item.starred, tags: item.tags };
}

export type BulkMarks<T> = {
  items: T[];
  count: number;
  tags: string[];
  allStarred: boolean;
  onStar: () => void;
  onTag: (tag: string) => void;
  onUntag: (tag: string) => void;
  onClear: () => void;
};

// The selection of a marked list: which ids are chosen and the ways to change that.
function useSelection() {
  const [selected, setSelected] = useState<Set<string>>(() => new Set());
  const toggleSelected = (id: string) => setSelected((set) => toggled(set, id));
  // Ctrl-shift-click: every id between the last one clicked and this one joins the selection.
  const selectMany = (ids: string[]) => setSelected((set) => new Set([...set, ...ids]));
  // These and nothing else, as a plain click in a file explorer picks.
  const selectOnly = (ids: string[]) => setSelected(new Set(ids));
  // Items that are gone (deleted, removed) leave the selection too.
  const deselect = (ids: string[]) => setSelected((set) => new Set([...set].filter((id) => !ids.includes(id))));
  return { selected, setSelected, toggleSelected, selectMany, selectOnly, deselect };
}

// One list of marked images: its filter, its selection and the calls that change them. A page
// that sends the filter to the server holds it itself and passes `[filter, setFilter]` in.
export function useMarked<T extends MarkedItem>(list: T[], setList: ListSetter<T>, mark: MarkCall, showBanner: Toaster,
  held: [Filter, (filter: Filter) => void] | null = null) {
  const own = useState<Filter>(NO_FILTER);
  const [filter, setFilter] = held || own;
  const { selected, setSelected, toggleSelected, selectMany, selectOnly, deselect } = useSelection();
  const apply = (ids: string[], change: MarkChange) =>
    mark(ids, change)
      .then((answer) => setList((current) => current && merged(current, answer.items)))
      .catch((error) => showBanner.error(error));
  const shown = applyFilter(list, filter);
  // A filter that hides selected items takes them out of the selection, so a bulk action never
  // acts on what is not on screen.
  useEffect(() => {
    const isShown = new Set(shown.map((item) => item.id));
    setSelected((set) => ([...set].every((id) => isShown.has(id)) ? set : new Set([...set].filter((id) => isShown.has(id)))));
  }, [filter]);
  const chosen = list.filter((item) => selected.has(item.id));
  const chosenIds = () => chosen.map((item) => item.id);
  const bulk: BulkMarks<T> = {
    items: chosen,
    count: chosen.length,
    tags: [...new Set(chosen.flatMap(tagsOf))],
    allStarred: chosen.length > 0 && chosen.every((item) => item.starred),
    onStar: () => apply(chosenIds(), { starred: !chosen.every((item) => item.starred) }),
    onTag: (tag) => apply(chosenIds(), { add_tags: [tag] }),
    onUntag: (tag) => apply(chosenIds(), { remove_tags: [tag] }),
    onClear: () => setSelected(new Set()),
  };
  return { filter, setFilter, shown, selected, toggleSelected, selectMany, selectOnly, deselect, bulk, apply };
}

export type Marked<T extends MarkedItem = MarkedItem> = ReturnType<typeof useMarked<T>>;

type MarksBulkProps<T extends MarkedItem> = {
  marked: Marked<T>;
  onBuild?: ((items: T[]) => void) | null;
  onCatalog?: ((items: T[]) => void) | null;
  // "match size to one picture…" under "more" (shared/match_size.tsx).
  onMatch?: ((items: T[]) => void) | null;
  // The selection as the make list reads it (shared/make_list.tsx): its entries go under "more".
  makeOf?: ((items: T[]) => MakeSubject[]) | null;
  // What the place adds to a make (its callbacks).
  makeContext?: MakeContext;
  // A way picked on export's menu, for the selection; `canContact` offers a contact sheet.
  onExport?: ((way: ExportWay, items: T[]) => void) | null;
  canContact?: boolean;
  onKeep?: ((items: T[]) => void) | null;
  allKept?: boolean;
  onCompare?: ((items: T[]) => void) | null;
  onDelete?: ((items: T[]) => void) | null;
  // *again…* of the one selected, where it can be asked again (the assets).
  onAgain?: ((item: T) => void) | null;
};

type MarksProps<T extends MarkedItem> = Pick<MarksBulkProps<T>, "marked" | "onBuild" | "onExport" | "onKeep" | "onDelete"> & {
  items: ReadonlyArray<FilterItem>;
  totals?: { all: number; starred: number; tags: TagCount[] } | null;
  shown?: number;
  searchable?: boolean;
  bulk?: boolean;
};

// `onBuild`, when given, adds "build sprites" to the bulk bar and is called with
// the selected items (the gallery passes it; the library's entries are not renders).
// `onExport` adds "export", a menu of ways (shared/exportdialog.tsx), and hears the way picked, and `onCompare`
// for "compare", offered while 2 to 4 are selected. `searchable` turns on the search box.
// `bulk={false}` leaves the selection bar out, for a page that draws it elsewhere with
// `MarksBulk` (the gallery and library dock it above their key hints, over the grid).
// `onDelete` adds the bar's "remove N…".
// `totals` and `shown` are the server's counts, for a list held a page at a time (see FilterBar).
export function Marks<T extends MarkedItem>({ marked, items, totals, shown, onBuild, onExport, onKeep, onDelete, searchable, bulk = true }: MarksProps<T>): JSX.Element {
  return <>{(totals ? totals.all : items.length) > 0 && <FilterBar items={items} totals={totals}
      filter={marked.filter} onChange={marked.setFilter} shown={shown ?? marked.shown.length} searchable={searchable} />}
    {bulk && <MarksBulk marked={marked} onBuild={onBuild} onExport={onExport}
      onKeep={onKeep} onDelete={onDelete} />}</>;
}

// Each handler given, bound to the selection.
const withAll = <T,>(items: T[], handler: ((items: T[]) => void) | null | undefined) => (handler ? () => handler(items) : undefined);

export function MarksBulk<T extends MarkedItem>({ marked, onBuild, onCatalog, onMatch, makeOf, makeContext, onExport, canContact, onKeep, allKept, onCompare, onDelete, onAgain }: MarksBulkProps<T>): JSX.Element | null {
  const showBanner = useBanner();
  if (marked.selected.size === 0) return null;
  const items = marked.bulk.items;
  const subjects = makeOf ? makeOf(items) : null;
  return <BulkBar {...marked.bulk}
    pictures={subjects?.map(editPicture)}
    onCompare={withAll(items, onCompare)}
    onAgain={onAgain && items.length === 1 ? () => onAgain(items[0]) : undefined}
    onBuild={withAll(items, onBuild)}
    onCatalog={withAll(items, onCatalog)}
    onMatch={withAll(items, onMatch)}
    make={subjects && makeItems(subjects, makeContext)}
    onMake={subjects && ((id) => { runMake(id, subjects, makeContext).catch((error) => showBanner.error(error)); })}
    onExport={onExport ? (way) => onExport(way, items) : undefined}
    canContact={canContact}
    onKeep={withAll(items, onKeep)}
    allKept={allKept}
    onDelete={withAll(items, onDelete)} />;
}

// `labels` names it off and on where it is not a selection for the bulk bar (a result picked).
type PickTickProps = { on: boolean; onClick: () => void; labels?: [off: string, on: string] };

// A tile's selection tick.
export function PickTick({ on, onClick, labels }: PickTickProps): JSX.Element {
  const [offLabel, onLabel] = labels || [t("select for bulk marks"), t("deselect")];
  const handleClick = (event: MouseEvent) => {
    event.stopPropagation();
    onClick();
  };
  return <button type="button" class={"sel-box" + (on ? " on" : "")} aria-pressed={on}
    aria-label={on ? onLabel : offLabel}
    onClick={handleClick}>
    {on && <IconCheck size="xs" />}</button>;
}
