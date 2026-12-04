// "By sweep": the renders a sweep made (generate_sweep.tsx), one table per sweep. A sweep with one
// setting is a row of columns, one with two is rows by columns, and each cell holds the renders
// drawn with those values -- the same seeds in every cell -- so a cell is compared with its
// neighbours by eye, and the winner is kept with the tile's own keep button.

import type { JSX } from "preact";
import { t, tn } from "../lib/i18n.js";

type Render = Schema<"Render">;
type SweepAxis = { label: string };
// What a sweep's render carries in `params.sweep`: the sweep, its settings and this cell's values.
type SweepMark = { id: string; axes: SweepAxis[]; values: number[] };

export type SweepGroup = {
  id: string;
  axes: SweepAxis[];
  first: SweepAxis;
  second: SweepAxis | undefined;
  rows: number[];
  cols: number[];
  cell: (row: number | null, col: number) => Render[];
  items: Render[];
};
export type SweepLayout = { groups: SweepGroup[]; ungrouped: Render[] };

type GroupBuild = Omit<SweepGroup, "cell" | "items"> & { cells: Map<string, Render[]> };

// the server writes `params.sweep` as a SweepMark; the schema keeps it an open object
const sweepOf = (image: Render): SweepMark | null => ((image.params && image.params.sweep) as SweepMark | undefined) || null;
export const hasSweeps = (images: ReadonlyArray<Render>): boolean => images.some(sweepOf);

// Puts one render of `sweep` into its group's cell, starting the group when it is the first.
function addToGroup(byId: Map<string, GroupBuild>, sweep: SweepMark, image: Render): void {
  if (!byId.has(sweep.id)) {
    const [first, second] = sweep.axes;
    byId.set(sweep.id, { id: sweep.id, axes: sweep.axes, cells: new Map(), rows: [], cols: [], first, second });
  }
  const group = byId.get(sweep.id) as GroupBuild; // set just above when missing
  const [a, b] = sweep.values;
  const row = group.second ? a : null;
  const col = group.second ? b : a;
  if (row !== null && !group.rows.includes(row)) group.rows.push(row);
  if (!group.cols.includes(col)) group.cols.push(col);
  const key = `${row}|${col}`;
  const cell = group.cells.get(key) || [];
  cell.push(image);
  group.cells.set(key, cell);
}

// [{id, axes, rows, cols, cell(r, c) -> images, count}] in the order the sweeps were first seen,
// and the renders that belong to none.
export function sweepGroups(images: ReadonlyArray<Render>): SweepLayout {
  const byId = new Map<string, GroupBuild>();
  const ungrouped: Render[] = [];
  for (const image of images) {
    const sweep = sweepOf(image);
    if (sweep) addToGroup(byId, sweep, image);
    else ungrouped.push(image);
  }
  const groups = [...byId.values()].map((group) => {
    const rows = group.rows.sort((x, y) => x - y);
    const cols = group.cols.sort((x, y) => x - y);
    const cell = (row: number | null, col: number) => group.cells.get(`${row}|${col}`) || [];
    // Its renders cell by cell, row by row: the order the table draws them in, which the
    // cursor, the viewer and the details view's rows walk (sorted by the settings swept).
    const items = (group.second ? rows : [null]).flatMap((row) => cols.flatMap((col) => cell(row, col)));
    return { ...group, rows, cols, cell, items };
  });
  return { groups, ungrouped };
}

type Tile = (image: Render, index: number) => JSX.Element;
type DrawProps = { tile: Tile; ordered: ReadonlyArray<Render>; isDrawn: (image: Render) => boolean };

function SweepTable({ group, tile, ordered, isDrawn }: DrawProps & { group: SweepGroup }): JSX.Element {
  const rows = group.second ? group.rows : [null];
  const cellLabel = (row: number | null, col: number) =>
    group.axes.map((axis, i) => `${axis.label} ${group.second ? [row, col][i] : col}`).join(", ");
  return <div class="sweep-table" style={`grid-template-columns: ${group.second ? "auto " : ""}repeat(${group.cols.length}, minmax(0, 1fr))`}>
    {group.second && <span class="sweep-corner hint">{group.first.label} ↓ · {group.second.label} →</span>}
    {group.cols.map((col) => <span class="sweep-head" key={"c" + col}>{(group.second || group.first).label} {col}</span>)}
    {rows.map((row) => <>{group.second && <span class="sweep-head side" key={"r" + row}>{group.first.label} {row}</span>}
      {group.cols.map((col) => <div class="sweep-cell" key={`${row}|${col}`} aria-label={cellLabel(row, col)}>
        {group.cell(row, col).filter(isDrawn).map((image) => tile(image, ordered.indexOf(image)))}
      </div>)}</>)}
  </div>;
}

// A sweep's head: the settings it swept and how many it made; with no group, the renders from none.
export function SweepHead({ group }: { group: SweepGroup | null }): JSX.Element {
  if (!group) return <div class="group-head"><span class="group-num">{t("not from a sweep")}</span></div>;
  return <div class="group-head">
    <span class="group-num">{t("sweep")}</span>
    <span class="group-text">{group.axes.map((axis) => axis.label).join(" × ")}</span>
    <span class="hint">{tn(group.items.length, "{n} render", "{n} renders")}</span>
  </div>;
}

type SweepGroupsProps = DrawProps & { laid: SweepLayout };

export function SweepGroups({ laid, tile, ordered, isDrawn }: SweepGroupsProps): JSX.Element {
  return <div class="sweep-groups">
    {laid.groups.map((group) => <section class="sweep-group" key={group.id} aria-label={t("sweep")}>
      <SweepHead group={group} />
      <SweepTable group={group} tile={tile} ordered={ordered} isDrawn={isDrawn} />
    </section>)}
    {laid.ungrouped.some(isDrawn) && <section class="sweep-group">
      <SweepHead group={null} />
      <div class="gallery-grid">{laid.ungrouped.filter(isDrawn).map((image) => tile(image, ordered.indexOf(image)))}</div>
    </section>}
  </div>;
}
