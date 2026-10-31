// @ts-check
"use strict";

// A grid of ticks (assets canvas 2026-10-31, 6A): rows down, columns across, a `Check` in each
// cell. The settings page's "check grid" row kind draws one (settings › gallery: tile parts by
// place). `value` maps each column to the rows ticked in it; `onChange(next)` hears the whole
// map after one tick, rows in their order.

import { html } from "../lib/html.js";
import { t } from "../lib/i18n.js";
import { Check } from "./toggles.js";

/**
 * @param {{
 *   label: string,
 *   rows: ReadonlyArray<readonly [string, string]>,
 *   columns: ReadonlyArray<readonly [string, string]>,
 *   value: Record<string, string[]>,
 *   onChange: (next: Record<string, string[]>) => void,
 * }} props
 */
export function CheckGrid({ label, rows, columns, value, onChange }) {
  const has = (column, row) => (value[column] || []).includes(row);
  const tick = (column, row, on) => {
    const now = new Set(value[column] || []);
    if (on) now.add(row); else now.delete(row);
    onChange({ ...value, [column]: rows.map(([id]) => id).filter((id) => now.has(id)) });
  };
  return html`<table class="check-grid" aria-label=${label}>
    <thead><tr><td></td>
      ${columns.map(([id, name]) => html`<th key=${id} scope="col">${name}</th>`)}</tr></thead>
    <tbody>${rows.map(([row, rowName]) => html`<tr key=${row}>
      <th scope="row">${rowName}</th>
      ${columns.map(([column, columnName]) => html`<td key=${column}>
        <${Check} checked=${has(column, row)} ariaLabel=${t("{row} in {place}", { row: rowName, place: columnName })}
          onChange=${(e) => tick(column, row, /** @type {HTMLInputElement} */ (e.currentTarget).checked)} />
      </td>`)}
    </tr>`)}</tbody>
  </table>`;
}
