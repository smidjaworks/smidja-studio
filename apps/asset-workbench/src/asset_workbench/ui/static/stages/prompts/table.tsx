// The prompts step's batch (prompts.tsx): its head (counts, the filter, my own, saved prompts and
// more), the table of rows (batch_row.tsx), and the bar that acts on the rows selected, docked in
// the key hints.

import type { JSX } from "preact";
import { t } from "../../lib/i18n.js";
import { ComfyNotice } from "../../shared/comfy_status.js";
import { Check } from "../../ui/toggles.js";
import { TextField } from "../../ui/fields.js";
import { MenuButton } from "../../ui/menus.js";
import { KeyHints } from "../../ui/key_hints.js";
import { EmptyState, NoMatch } from "../../ui/empty.js";
import { IconBookmark, IconMore, IconPlus, IconText } from "../../ui/icons.js";
import { StaleNote } from "../../shared/row_render.js";
import type { RowRenderState } from "../../shared/row_render.js";
import { RemoveSelected, SelectionBar } from "../../shared/selection_bar.js";
import { BatchRow } from "./batch_row.js";
import { CopyToTab } from "./prompt_copy.js";
import type { BatchRow as Row } from "./prompts_model.js";
import type { Table } from "./use_table.js";

type CopyToTabProps = Parameters<typeof CopyToTab>[0];

type BulkProps = {
  table: Table;
  rr: RowRenderState;
  tabs: CopyToTabProps["tabs"] | null | undefined;
  workflows: CopyToTabProps["workflows"];
  onTabsChanged: CopyToTabProps["onDone"];
  onSave: (rows: Row[]) => unknown;
};

// The bar over the rows selected (some are): render them, save them, copy them to a tab, remove them.
export function Bulk({ table, rr, tabs, workflows, onTabsChanged, onSave }: BulkProps): JSX.Element {
  const { selected, chosenAt, chosenRows } = table;
  return <SelectionBar count={selected.size} label={t("selected prompts")} onClear={() => table.setSelected(new Set())}>
    <span class="bulk-group">
      {rr.isReady && <button type="button" class="btn tonal small" onClick={() => rr.renderSome(chosenAt)}>
        {t("render ×{per}", { per: rr.per })}</button>}
      <button type="button" class="btn tonal small" onClick={() => onSave(chosenRows)}>
        <IconBookmark size="sm" /> {t("add to saved prompts")}</button>
      {tabs && <CopyToTab tabs={tabs} workflows={workflows} prompts={chosenRows} onDone={onTabsChanged} />}
    </span>
    <RemoveSelected count={selected.size} onClick={() => table.setRemoving(chosenRows.map((row) => row.rid as string))} />
  </SelectionBar>;
}

type TableHeadProps = {
  rows: Row[];
  rendered: number;
  kept: number;
  table: Table;
  savedCount: number;
  isLibraryOpen: boolean;
  moreItems: MenuItem[];
  onOwn: () => void;
  onLibrary: () => void;
  onMore: (id: string) => void;
};

// "prompts": how many, rendered, kept, yours and culled; the filter; my own; saved prompts; more.
export function TableHead({ rows, rendered, kept, table, savedCount, isLibraryOpen, moreItems, onOwn, onLibrary, onMore }: TableHeadProps): JSX.Element {
  const yours = rows.filter((row) => row.yours).length;
  const culled = rows.filter((row) => row.culled).length;
  return <div class="stage-head section ptable-head" role="group" aria-label={t("the prompts")}>
    <span class="stage-title">{t("prompts")}</span>
    <span class="pcount">{rows.length}</span>
    {rows.length > 0 && <span class="hint">{t("{rendered} rendered · {kept} kept · saved as you edit", { rendered, kept })}{
      yours ? " · " + t("{n} yours", { n: yours }) : ""}{culled ? " · " + t("{n} culled", { n: culled }) : ""}</span>}
    <span class="grow"></span>
    {rows.length > 0 && <TextField bare className="select text ptable-filter" ariaLabel={t("filter the prompts")}
      placeholder={t("filter")} value={table.filter} onInput={(event) => table.setFilter(event.currentTarget.value)} />}
    <button type="button" class="btn tonal small" onClick={onOwn}><IconPlus size="sm" /> {t("my own")}</button>
    <button type="button" class={"btn tonal small" + (isLibraryOpen ? " on" : "")} aria-expanded={isLibraryOpen}
      onClick={onLibrary}><IconBookmark size="sm" /> {t("saved prompts")}
      <span class="pcount">{savedCount}</span></button>
    <MenuButton label={t("more for the prompts")} icon={<IconMore size="md" />} items={moreItems} onPick={onMore} />
  </div>;
}

type RowsTableProps = { rows: Row[]; table: Table; row: (at: number) => JSX.Element };

function RowsTable({ rows, table, row }: RowsTableProps): JSX.Element {
  return <div class="plist"><table class="ptable" aria-label={t("prompts")}>
    <thead><tr>
      <th class="pt-sel"><Check ariaLabel={t("select every prompt shown")} checked={table.isAllShown}
        onChange={(event) => table.selectShown((event.currentTarget as HTMLInputElement).checked)} /></th>
      <th class="pidx" aria-label={t("number")}></th>
      <th class="plabel">{t("label")}</th>
      <th>{t("prompt")}</th>
      <th class="pt-takes">{t("takes")}</th>
      <th class="pt-state">{t("state")}</th>
      <th class="rowacts" aria-label={t("actions")}></th>
    </tr></thead>
    {table.shown.map(row)}
  </table></div>;
}

type RowContext = Omit<Parameters<typeof BatchRow>[0], "row" | "at" | "isSelected" | "isCursor" | "isKept" | "loop">;

type PromptsTableProps = {
  rows: Row[];
  table: Table;
  rr: RowRenderState;
  context: RowContext;
  refining: ReadonlyArray<Parameters<typeof BatchRow>[0]["loop"]>;
  isKept: (row: Row) => boolean;
  bulk: JSX.Element | null;
  onOwn: () => void;
};

// The rows, or why there are none to show; then the key hints with the selection bar docked.
export function PromptsTable({ rows, table, rr, context, refining, isKept, bulk, onOwn }: PromptsTableProps): JSX.Element {
  const drawRow = (at: number) => {
    const row = rows[at];
    return <BatchRow key={row.rid || row.index} {...context} row={row} at={at} loop={refining[at]}
      isSelected={!!row.rid && table.selected.has(row.rid)} isCursor={row.rid === table.cursorRid} isKept={isKept(row)} />;
  };
  return <div class="stage-body ptable-body">
    <StaleNote rr={rr} primary={false} />
    {rr.isReady && <ComfyNotice compact />}
    {rows.length === 0
      ? <EmptyState inline icon={IconText} title={t("no prompts yet")}
          action={<button type="button" class="btn tonal small" onClick={onOwn}><IconPlus size="sm" /> {t("write my own")}</button>}>
          {t("Write some with the line above, or add your own: no model needed.")}</EmptyState>
      : table.shown.length === 0
      ? <NoMatch inline title={t("no prompt matches “{filter}”", { filter: table.filter })} clear={t("clear the filter")}
          onClear={() => table.setFilter("")} />
      : <RowsTable rows={rows} table={table} row={drawRow} />}
    {rows.length > 0 && <KeyHints scope="prompts" dock={bulk} />}
  </div>;
}
