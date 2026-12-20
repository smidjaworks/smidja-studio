// A table of rows a person looks through, sorts, selects and acts on (desktop look canvas
// 2026-12-04, L2): any place's list as rows rather than tiles. The prompts table's look (`.ptable`,
// whose rules `.dtable` shares): a check column, the keyboard's row lit (`.cursor`), the selected
// ones tinted, and a row's own actions shown at its end while it is hovered or under the cursor.
//
// The columns are data: `{id, label, cell(row)}`, with `name` (a heading that is a mark, not
// words), `width`, `className` and `sortable`. The rows come in `groups`, each with an optional
// `head` the caller draws (a run's title and *keep these N*), a heading row across the table; one
// group with no head is a flat table (`oneGroup(rows)`). A sortable heading is a button: a click
// calls `onSort(id)`, and `sort` (lib/table_sort.ts, the caller's state) lights it with its
// direction and `aria-sort`.
//
// The keyboard is the grid's (lib/gridcursor.ts): every row carries `data-at` (`atOf(row)`, its
// place in the order the cursor walks), so `useGridCursor` with its `gridRef` on `boxRef` moves
// up and down the rows as it does along tiles, and `cursor` is the row it is on. A click on a row
// that is not on one of its controls calls `onRowClick` (the caller picks, as a tile's click
// does), a double-click `onOpen`. `check` adds the check column (and the heading's tick for
// every row, `check.all`): a row's tick is how its selection is said (a plain table's row cannot
// be `aria-selected`), and the cursor's row is `aria-current`. `size` (s, m, l) is the row's height, as a picture cell (`.dt-pic`)
// is drawn: 22, 32 or 64 px. No rows draws `empty` instead (an EmptyState or a NoMatch).
//
// A row edited in place (setup's lists, TODO canvas 2026-12-19, ok-a2): `replace(row)` answers the
// rows drawn instead of that row (its form and its foot), else null; `lead` is drawn the same way
// before every group's rows (a new one being added), and keeps the table up while there are none.

import { Fragment } from "preact";
import type { ComponentChildren, JSX, RefObject } from "preact";
import { Check } from "./toggles.js";
import { IconChevronDown, IconChevronUp } from "./icons.js";
import { ariaSortOf } from "../lib/table_sort.js";
import type { TableSort } from "../lib/table_sort.js";

export type Column<R> = {
  id: string;
  label: ComponentChildren;
  name?: string;
  width?: string;
  className?: string;
  sortable?: boolean;
  cell: (row: R) => ComponentChildren;
};
// `className` is the group's own on its `tbody` (the jobs page's `.jobs-group running`).
export type TableGroup<R> = { key: string; head?: ComponentChildren; rows: ReadonlyArray<R>; className?: string };
export type TableSize = "s" | "m" | "l";
export type TableCheck<R> = {
  label: (row: R) => string;
  onCheck: (row: R) => void;
  all?: { label: string; checked: boolean; onChange: (on: boolean) => void } | null;
};

export const oneGroup = <R,>(rows: ReadonlyArray<R>): TableGroup<R>[] => [{ key: "all", rows }];

// A click that lands on a control in the row (a star, a menu, the check), or in the cell that
// holds the check or the actions (a near miss), is that control's.
const isOnControl = (event: MouseEvent): boolean =>
  !!(event.target as Element | null)?.closest?.("button, a, input, label, select, textarea, [role=menu], .dt-check, .dt-acts");

type DataTableProps<R> = {
  label: string;
  columns: ReadonlyArray<Column<R>>;
  groups: ReadonlyArray<TableGroup<R>>;
  keyOf: (row: R) => string;
  atOf: (row: R) => number;
  cursor?: number | null;
  isSelected?: (row: R) => boolean;
  onRowClick?: ((event: MouseEvent, row: R, at: number) => void) | null;
  onRowMenu?: ((event: MouseEvent, row: R, at: number) => void) | null;
  onOpen?: ((row: R, at: number) => void) | null;
  sort?: TableSort;
  onSort?: ((column: string) => void) | null;
  check?: TableCheck<R> | null;
  actions?: ((row: R) => ComponentChildren) | null;
  actionsLabel?: string;
  rowClass?: ((row: R) => string) | null;
  size?: TableSize;
  boxRef?: RefObject<HTMLDivElement | null>;
  empty?: ComponentChildren;
  className?: string;
  replace?: ((row: R) => ComponentChildren | null) | null;
  lead?: ComponentChildren;
};

type HeadingProps<R> = { column: Column<R>; sort: TableSort; onSort?: ((column: string) => void) | null };

// One heading: a button that sorts by its column when it can, with the direction it sorts in.
function Heading<R>({ column, sort, onSort }: HeadingProps<R>): JSX.Element {
  const ariaSort = ariaSortOf(sort, column.id);
  const mark = ariaSort === "ascending" ? <IconChevronUp size="sm" /> : ariaSort === "descending" ? <IconChevronDown size="sm" /> : null;
  const canSort = !!(column.sortable && onSort);
  return <th scope="col" class={"dt-col-" + column.id + (column.className ? " " + column.className : "")}
    style={column.width ? { width: column.width } : undefined} aria-sort={canSort ? ariaSort : undefined}
    aria-label={column.name}>
    {canSort
      ? <button type="button" class={"dt-sort" + (mark ? " on" : "")} title={column.name}
          onClick={() => onSort!(column.id)}>{column.label}{mark}</button>
      : column.label}
  </th>;
}

function HeadRow<R>({ props }: { props: DataTableProps<R> }): JSX.Element {
  const { columns, sort = null, onSort, check, actions, actionsLabel } = props;
  const all = check?.all;
  return <thead><tr>
    {check && <th class="dt-check">{all && <Check ariaLabel={all.label} checked={all.checked}
      onChange={(event) => all.onChange((event.currentTarget as HTMLInputElement).checked)} />}</th>}
    {columns.map((column) => <Heading key={column.id} column={column} sort={sort} onSort={onSort} />)}
    {actions && <th class="dt-acts" aria-label={actionsLabel}></th>}
  </tr></thead>;
}

function Row<R>({ props, row }: { props: DataTableProps<R>; row: R }): JSX.Element {
  const { columns, atOf, cursor = null, isSelected, onRowClick, onRowMenu, onOpen, check, actions, rowClass } = props;
  const at = atOf(row);
  const isOn = !!isSelected && isSelected(row);
  const classes = ["dt-row", at === cursor && "cursor", isOn && "selected", rowClass && rowClass(row)].filter(Boolean).join(" ");
  return <tr class={classes} data-at={at} aria-current={at === cursor ? "true" : undefined}
    onClick={onRowClick ? (event) => { if (!isOnControl(event)) onRowClick(event, row, at); } : undefined}
    onContextMenu={onRowMenu ? (event) => onRowMenu(event, row, at) : undefined}
    onDblClick={onOpen ? (event) => { if (!isOnControl(event)) onOpen(row, at); } : undefined}>
    {check && <td class="dt-check"><Check ariaLabel={check.label(row)} checked={isOn} onChange={() => check.onCheck(row)} /></td>}
    {columns.map((column) => <td key={column.id} class={"dt-col-" + column.id + (column.className ? " " + column.className : "")}>
      {column.cell(row)}</td>)}
    {actions && <td class="dt-acts"><span class="rowacts">{actions(row)}</span></td>}
  </tr>;
}

function spanOf<R>(props: DataTableProps<R>): number {
  return props.columns.length + (props.check ? 1 : 0) + (props.actions ? 1 : 0);
}

// A row, or what `replace` draws in its place.
function RowOrOwn<R>({ props, row }: { props: DataTableProps<R>; row: R }): JSX.Element {
  const own = props.replace ? props.replace(row) : null;
  return own != null ? <>{own}</> : <Row props={props} row={row} />;
}

export function DataTable<R>(props: DataTableProps<R>): JSX.Element {
  const { label, groups, keyOf, size = "m", boxRef, empty = null, className = "", lead = null } = props;
  if (!lead && !groups.some((group) => group.rows.length > 0 || group.head)) return <>{empty}</>;
  return <div ref={boxRef} class={"dtable-box" + (className ? " " + className : "")}>
    <table class={"dtable dt-" + size} aria-label={label}>
      <HeadRow props={props} />
      {groups.map((group) => <tbody key={group.key} class={"dt-group" + (group.className ? " " + group.className : "")}>
        {group.head && <tr class="dt-head-row"><th scope="rowgroup" colSpan={spanOf(props)}>{group.head}</th></tr>}
        {lead && group === groups[0] && <Fragment key="lead">{lead}</Fragment>}
        {group.rows.map((row) => <RowOrOwn key={keyOf(row)} props={props} row={row} />)}
      </tbody>)}
    </table>
  </div>;
}
