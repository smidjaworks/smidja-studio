// A group's head in a `.game-table` (sounds in the game export canvas 2026-12-29): the chevron that
// folds it (tree_row.tsx's), its name, the folder its files go to in mono, and how many at the end.
// The row spans the table; the rows of the group follow it while it is open.

import type { JSX } from "preact";
import { TreeFold } from "./tree_row.js";

type TableGroupProps = { name: string; where?: string; count: string; span: number; open: boolean; onFold: (open: boolean) => void };

export function TableGroup({ name, where = "", count, span, open, onFold }: TableGroupProps): JSX.Element {
  return (
    <tr class="table-group"><td colSpan={span}><div class="table-group-head">
      <TreeFold open={open} onFold={onFold} label={name} />
      <b>{name}</b>
      <span class="hint mono grow one-line" title={where}>{where}</span>
      <span class="hint">{count}</span>
    </div></td></tr>
  );
}
