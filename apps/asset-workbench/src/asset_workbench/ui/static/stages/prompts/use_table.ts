// The prompts step's table (prompts.tsx): the filter typed over it, the rows selected and the
// keyboard's row (by `rid`), and the keys of the `prompts` scope, which move a cursor over the
// rows and act on the row it is on. Escape clears the selection first, then the cursor.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { w } from "../../lib/i18n.js";
import { defineKeys, useKeymap } from "../../lib/keymap.js";
import { toggled } from "../../lib/collections.js";
import type { RowRenderState } from "../../shared/row_render.js";
import { folded } from "./prompts_model.js";
import type { BatchRow } from "./prompts_model.js";

// The step's keys (settings › keys, `prompts`): a cursor over the table's rows, and what it does
// to the row it is on. Escape clears the selection first, then the cursor.
defineKeys("prompts", {
  move: { keys: ["arrowup", "arrowdown"], label: w("move"), fixed: true },
  select: { keys: ["x"], label: w("select") },
  edit: { keys: ["enter"], label: w("edit the row in place"), fixed: true },
  render: { keys: ["r"], label: w("render") },
  remove: { keys: ["d"], label: w("delete") },
  clear: { keys: ["escape"], label: w("clear the selection"), fixed: true },
});

// The rows the filter leaves, by their place in the batch.
const shownOf = (rows: ReadonlyArray<BatchRow>, filter: string): number[] => {
  const needle = folded(filter);
  return rows.map((_, i) => i).filter((i) => !needle || folded(rows[i].prompt).includes(needle) || folded(rows[i].label).includes(needle));
};

export function useTable(rows: BatchRow[]) {
  const [selected, setSelected] = useState<Set<string>>(() => new Set());
  const [cursorRid, setCursorRid] = useState<string | null>(null);
  const [filter, setFilter] = useState("");
  const [removing, setRemoving] = useState<string[] | null>(null);
  const shown = shownOf(rows, filter);
  const chosenAt = rows.map((row, i) => (row.rid && selected.has(row.rid) ? i : -1)).filter((i) => i >= 0);
  // A row gone (removed, replaced) leaves the selection.
  useEffect(() => {
    const live = new Set(rows.map((row) => row.rid));
    if ([...selected].some((rid) => !live.has(rid))) setSelected(new Set([...selected].filter((rid) => live.has(rid))));
    if (cursorRid && !live.has(cursorRid)) setCursorRid(null);
  }, [rows]);
  const select = (at: number, on: boolean) => setSelected((now) => toggled(now, rows[at].rid as string, on)); // every row has its rid by the time it is drawn
  const isAllShown = shown.length > 0 && shown.every((i) => selected.has(rows[i].rid as string));
  const selectShown = (on: boolean) => setSelected(on ? new Set([...selected, ...shown.map((i) => rows[i].rid as string)]) : new Set());
  return { selected, setSelected, cursorRid, setCursorRid, filter, setFilter, removing, setRemoving, shown, chosenAt,
    chosenRows: chosenAt.map((i) => rows[i]), select, isAllShown, selectShown,
    cursorAt: cursorRid ? rows.findIndex((row) => row.rid === cursorRid) : -1,
    point: (at: number) => setCursorRid(rows[at]?.rid || null) };
}

export type Table = ReturnType<typeof useTable>;

type UseTableKeysOptions = {
  rows: BatchRow[];
  table: Table;
  rr: RowRenderState;
  isActive: boolean;
  onEdit: (at: number) => void;
  onRemove: (at: number) => void;
};

// The cursor moves to the row before or after it among those shown, and into view.
function moveCursor(event: KeyboardEvent, rows: BatchRow[], table: Table): boolean {
  const { shown, cursorAt } = table;
  if (!shown.length) return false;
  const at = shown.indexOf(cursorAt);
  const next = event.key === "ArrowUp" ? (at <= 0 ? 0 : at - 1) : at < 0 ? 0 : Math.min(shown.length - 1, at + 1);
  event.preventDefault();
  table.setCursorRid(rows[shown[next]].rid || null);
  const element = document.querySelectorAll(".ptable tbody.prow")[next];
  if (element) element.scrollIntoView({ block: "nearest" });
  return true;
}

export function useTableKeys({ rows, table, rr, isActive, onEdit, onRemove }: UseTableKeysOptions): void {
  const { cursorAt, cursorRid, selected, shown } = table;
  useKeymap("prompts", {
    move: (event) => moveCursor(event, rows, table),
    // a cursor on a row (cursorAt >= 0) has its rid
    select: () => (cursorAt < 0 ? false : (table.select(cursorAt, !selected.has(cursorRid as string)), true)),
    edit: (event) => {
      if (cursorAt < 0 || rows[cursorAt].culled || rows[cursorAt].editing) return false;
      event.preventDefault();
      onEdit(cursorAt);
      return true;
    },
    render: () => (cursorAt < 0 || !rr.isReady ? false : (rr.renderOne(cursorAt), true)),
    remove: () => {
      if (cursorAt < 0) return false;
      // The cursor moves on to the next row shown (or the one before, at the end).
      const at = shown.indexOf(cursorAt);
      const next = shown[at + 1] ?? shown[at - 1];
      table.setCursorRid(next === undefined ? null : rows[next].rid || null);
      onRemove(cursorAt);
      return true;
    },
    clear: () => {
      if (selected.size) { table.setSelected(new Set()); return true; }
      if (cursorRid) { table.setCursorRid(null); return true; }
      return false;
    },
  }, { active: isActive });
}
