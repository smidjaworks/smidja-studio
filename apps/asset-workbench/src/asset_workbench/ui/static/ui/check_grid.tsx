// A grid of ticks (assets canvas 2026-10-31, 6A): rows down, columns across, a `Check` in each
// cell. The settings dialog's "check grid" row kind draws one (settings › gallery: tile parts by
// place). `value` maps each column to the rows ticked in it; `onChange(next)` hears the whole
// map after one tick, rows in their order.

import type { JSX } from "preact";
import { toggled } from "../lib/collections.js";
import { t } from "../lib/i18n.js";
import { Check } from "./toggles.js";

type Named = readonly [id: string, name: string];
type Ticks = Record<string, string[]>;

type CheckGridProps = {
  label: string;
  rows: ReadonlyArray<Named>;
  columns: ReadonlyArray<Named>;
  value: Ticks;
  onChange: (next: Ticks) => void;
};

export function CheckGrid({ label, rows, columns, value, onChange }: CheckGridProps): JSX.Element {
  const has = (column: string, row: string) => (value[column] || []).includes(row);
  const tick = (column: string, row: string, on: boolean) => {
    const now = toggled(new Set(value[column] || []), row, on);
    onChange({ ...value, [column]: rows.map(([id]) => id).filter((id) => now.has(id)) });
  };
  return (
    <table class="check-grid" aria-label={label}>
      <thead><tr><td></td>
        {columns.map(([id, name]) => <th key={id} scope="col">{name}</th>)}</tr></thead>
      <tbody>{rows.map(([row, rowName]) => (
        <tr key={row}>
          <th scope="row">{rowName}</th>
          {columns.map(([column, columnName]) => (
            <td key={column}>
              <Check checked={has(column, row)} ariaLabel={t("{row} in {place}", { row: rowName, place: columnName })}
                onChange={(e) => tick(column, row, (e.currentTarget as HTMLInputElement).checked)} />
            </td>
          ))}
        </tr>
      ))}</tbody>
    </table>
  );
}
