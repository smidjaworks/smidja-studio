"use strict";

// "By sweep": the renders a sweep made (generate_sweep.js), one table per sweep. A sweep with one
// setting is a row of columns, one with two is rows by columns, and each cell holds the renders
// drawn with those values -- the same seeds in every cell -- so a cell is compared with its
// neighbours by eye, and the winner is kept with the tile's own keep button.

import { html } from "../lib/html.js";
import { plural } from "../lib/format.js";

const sweepOf = (img) => (img.params && img.params.sweep) || null;
export const hasSweeps = (images) => images.some(sweepOf);

// [{id, axes, rows, cols, cell(r, c) -> images, count}] in the order the sweeps were first seen,
// and the renders that belong to none.
export function sweepGroups(images) {
  const byId = new Map();
  const ungrouped = [];
  for (const img of images) {
    const sweep = sweepOf(img);
    if (!sweep) { ungrouped.push(img); continue; }
    if (!byId.has(sweep.id)) {
      const [first, second] = sweep.axes;
      byId.set(sweep.id, { id: sweep.id, axes: sweep.axes, cells: new Map(), rows: [], cols: [], first, second });
    }
    const group = byId.get(sweep.id);
    const [a, b] = sweep.values;
    const row = group.second ? a : null;
    const col = group.second ? b : a;
    if (row !== null && !group.rows.includes(row)) group.rows.push(row);
    if (!group.cols.includes(col)) group.cols.push(col);
    const key = `${row}|${col}`;
    if (!group.cells.has(key)) group.cells.set(key, []);
    group.cells.get(key).push(img);
  }
  const groups = [...byId.values()].map((g) => ({
    ...g,
    rows: g.rows.sort((x, y) => x - y),
    cols: g.cols.sort((x, y) => x - y),
    cell: (r, c) => g.cells.get(`${r}|${c}`) || [],
    items: [...g.cells.values()].flat(),
  }));
  return { groups, ungrouped };
}

export function SweepGroups({ laid, tile, ordered, isDrawn }) {
  return html`<div class="sweep-groups">
    ${laid.groups.map((g) => {
      const rows = g.second ? g.rows : [null];
      return html`<section class="sweep-group" key=${g.id} aria-label="sweep">
        <div class="group-head">
          <span class="group-num">sweep</span>
          <span class="group-text">${g.axes.map((a) => a.label).join(" × ")}</span>
          <span class="hint">${plural(g.items.length, "render")}</span>
        </div>
        <div class="sweep-table" style=${`grid-template-columns: ${g.second ? "auto " : ""}repeat(${g.cols.length}, minmax(0, 1fr))`}>
          ${g.second && html`<span class="sweep-corner hint">${g.first.label} ↓ · ${g.second.label} →</span>`}
          ${g.cols.map((c) => html`<span class="sweep-head" key=${"c" + c}>${(g.second || g.first).label} ${c}</span>`)}
          ${rows.map((r) => html`${g.second && html`<span class="sweep-head side" key=${"r" + r}>${g.first.label} ${r}</span>`}
            ${g.cols.map((c) => html`<div class="sweep-cell" key=${`${r}|${c}`}
              aria-label=${`${g.axes.map((a, i) => `${a.label} ${g.second ? [r, c][i] : c}`).join(", ")}`}>
              ${g.cell(r, c).filter(isDrawn).map((img) => tile(img, ordered.indexOf(img)))}
            </div>`)}`)}
        </div>
      </section>`;
    })}
    ${laid.ungrouped.some(isDrawn) && html`<section class="sweep-group">
      <div class="group-head"><span class="group-num">not from a sweep</span></div>
      <div class="gallery-grid">${laid.ungrouped.filter(isDrawn).map((img) => tile(img, ordered.indexOf(img)))}</div>
    </section>`}
  </div>`;
}
