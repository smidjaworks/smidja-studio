// The assets as a table, the details view (desktop look canvas 2026-12-04, L2 and L5-L8): one row
// an asset, in the order the layout lays them out, its groups (a run, a prompt, a look, a sweep)
// heading rows with the tiles' own heads, so *keep these N*, renaming a look and the rest work
// as there. A click on a heading sorts by it: made by newest or oldest and the star by starred
// first are the sort menu's own (the server's); any other column sorts what is read, and the menu
// then says *by* it. The cursor, the selection, Enter and the selection bar are the tiles'.

import type { JSX } from "preact";
import { t } from "../../lib/i18n.js";
import { nextSort } from "../../lib/table_sort.js";
import type { TableSort } from "../../lib/table_sort.js";
import { DataTable, oneGroup } from "../../ui/data_table.js";
import type { TableGroup } from "../../ui/data_table.js";
import { ItemMenu } from "../../shared/item_menu.js";
import { TILE_PARTS } from "../../lib/show_parts.js";
import { assetWhat } from "../../shared/asset_tile.js";
import { runTitle } from "../../shared/assets_search.js";
import { LooksBar, LookHead, NotGroupedHead } from "../gallery_looks.js";
import { SweepHead } from "../gallery_sweeps.js";
import { EarlierToggle, GroupHead, PromptHead, SourceHead } from "./assets_groups.js";
import { assetColumns } from "./assets_columns.js";
import type { ColumnContext } from "./assets_columns.js";
import type { Entry } from "./assets_model.js";
import type { AssetsList } from "./use_assets_list.js";
import type { States } from "./use_states.js";
import type { Handoffs } from "./use_handoffs.js";
import type { AssetsGrid } from "./use_grid.js";

type Group = TableGroup<Entry>;
const ORDER = TILE_PARTS.map(([part]) => part);

// The sort the headings show: a column's, else the sort menu's (made, or the star).
export function tableSortOf(sort: string, byColumn: TableSort): TableSort {
  if (byColumn) return byColumn;
  if (sort === "starred") return { column: "star", direction: "descending" };
  return { column: "date", direction: sort === "oldest" ? "ascending" : "descending" };
}

// A heading clicked: made turns newest and oldest about, the star is starred first, any other
// column sorts by it (and turns it around on a second click).
export function sortByHeading(list: AssetsList, column: string): void {
  const { address, seeing } = list;
  if (column === "date" || column === "star") {
    seeing.setByColumn(null);
    address.setSort(column === "star" ? "starred" : !seeing.byColumn && address.sort === "newest" ? "oldest" : "newest");
    return;
  }
  seeing.setByColumn(nextSort(seeing.byColumn, column));
}

// Runs and prompts: each group under the tiles' own head.
function runAndPromptGroups(list: AssetsList, states: States, handoffs: Handoffs, tabNames: Record<string, string>): Group[] | null {
  const { runs, prompts, unfolded } = list.laid;
  if (runs) {
    return runs.map((g) => ({ key: g.key || "none", rows: g.items, head: g.source ? <SourceHead group={g} states={states} />
      : <GroupHead title={runTitle(g.id, g.tab, tabNames)} items={g.items} onKeepAll={states.keepAll} /> }));
  }
  if (!prompts) return null;
  return prompts.map((g) => ({
    key: String(g.index), rows: unfolded.has(g.index) ? [...g.items, ...g.earlier] : g.items,
    head: <><PromptHead group={g} onKeepAll={states.keepAll} onMoreLike={handoffs.moreLike} /><EarlierToggle group={g} list={list} /></>,
  }));
}

// Looks and sweeps: a look's head (renamed where it stands) or a sweep's, then what is in none.
function lookAndSweepGroups(list: AssetsList, states: States, handoffs: Handoffs, canBuild: boolean, canCatalog: boolean): Group[] | null {
  const { lookLayout, sweeps, looks } = list.laid;
  if (sweeps) {
    const rows = sweeps.ungrouped as unknown as Entry[]; // the rows handed in, as they were
    return [...sweeps.groups.map((g) => ({ key: g.id, head: <SweepHead group={g} />, rows: g.items as unknown as Entry[] })),
      ...(rows.length ? [{ key: "none", head: <SweepHead group={null} />, rows }] : [])];
  }
  if (!lookLayout) return null;
  if (!looks.looks) return oneGroup(lookLayout.ungrouped);
  const acts = { state: looks, onKeep: states.keepAll, onBuild: canBuild ? handoffs.toBuild : null, onCatalog: canCatalog ? handoffs.toCatalog : null };
  const ungrouped = lookLayout.ungrouped;
  return [...lookLayout.groups.filter((g) => g.items.length > 0).map((g) => ({ key: "look" + g.at, head: <LookHead props={acts} group={g} />, rows: g.items })),
    ...(ungrouped.length ? [{ key: "none", head: <NotGroupedHead state={looks} ungrouped={ungrouped} selected={list.marked.selected} />, rows: ungrouped }] : [])];
}

type RowActionsProps = { item: Entry; states: States; handoffs: Handoffs };

// A row's own actions, shown while it is hovered or under the cursor: keep, drop, and its ⋯ menu.
function RowActions({ item, states, handoffs }: RowActionsProps): JSX.Element {
  return <>
    <button type="button" class={"btn text small" + (item.state === "kept" ? " on" : "")} aria-pressed={item.state === "kept"}
      onClick={() => states.toggleKeep(item)}>{item.state === "kept" ? t("kept") : t("keep")}</button>
    <button type="button" class="btn text small" onClick={() => states.toggleDrop(item)}>{item.state === "dropped" ? t("restore") : t("drop")}</button>
    <ItemMenu label={t("more for {name}", { name: assetWhat(item) })} items={handoffs.alsoFor([item])} onRemove={() => states.setRemoving([item])} />
  </>;
}

type AssetsTableProps = ColumnContext & {
  states: States;
  handoffs: Handoffs;
  grid: AssetsGrid;
  canBuild: boolean;
  canCatalog: boolean;
  onOpen: (at: number) => void;
};

export function AssetsTable({ list, states, handoffs, grid, tabNames, workflows, canBuild, canCatalog, onOpen }: AssetsTableProps): JSX.Element {
  const { marked, laid, seeing, address } = list;
  const at = new Map(laid.ordered.map((item, i) => [item.id, i]));
  const groups = runAndPromptGroups(list, states, handoffs, tabNames) ?? lookAndSweepGroups(list, states, handoffs, canBuild, canCatalog) ?? oneGroup(laid.ordered);
  const isAll = laid.ordered.length > 0 && laid.ordered.every((item) => marked.selected.has(item.id));
  return <>
    {laid.lookLayout && <LooksBar state={laid.looks} shown={marked.shown} selected={marked.selected} onClear={marked.bulk.onClear} />}
    <DataTable label={t("assets")} columns={assetColumns({ list, tabNames, workflows }, ORDER)} groups={groups}
      keyOf={(item) => item.id} atOf={(item) => at.get(item.id) ?? -1} cursor={grid.cursor} size={list.tiles} boxRef={grid.gridRef}
      isSelected={(item) => marked.selected.has(item.id)} onRowClick={grid.clickTile} onOpen={(_item, i) => onOpen(i)}
      sort={tableSortOf(address.sort, seeing.byColumn)} onSort={(column) => sortByHeading(list, column)}
      rowClass={(item) => "asset-" + (item.state || "kept")}
      check={{
        label: (item) => t("select {name}", { name: assetWhat(item) }), onCheck: (item) => marked.toggleSelected(item.id),
        all: { label: t("select every asset shown"), checked: isAll,
          onChange: (on) => (on ? marked.selectMany(laid.ordered.map((item) => item.id)) : marked.deselect(laid.ordered.map((item) => item.id))) },
      }}
      actions={(item) => <RowActions item={item} states={states} handoffs={handoffs} />} actionsLabel={t("actions")} />
  </>;
}
