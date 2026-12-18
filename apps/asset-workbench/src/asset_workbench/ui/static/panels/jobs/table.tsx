// The jobs page's table (long-work canvas, J2): every job one row of a `DataTable`, grouped as the
// work stands (running, here, waiting its turn, waits for you, ended), each group a heading row.
// A row's columns: what it is and where it is at, how far, how long; its buttons at its end, always
// shown. The row named in the address (`?job=<id>`, a working toast's *jobs →*) is lit and scrolled to.

import type { JSX } from "preact";
import { useEffect, useRef } from "../../vendor/hooks.module.js";
import { t } from "../../lib/i18n.js";
import { DataTable } from "../../ui/data_table.js";
import type { Column, TableGroup } from "../../ui/data_table.js";
import { HowFarCell, JobCell, RowButtons, TimeCell } from "./cells.js";
import { GROUPS, GROUP_WORDS } from "./rows.js";
import type { JobRow, RowButton } from "./rows.js";

// A row as the page lists it: the row, and the buttons the page adds (a render's *open in generate →*).
export type PageRow = { row: JobRow; more: RowButton[] };

// Its columns, worded when drawn (the language is chosen after this module loads).
const columnsOf = (): Column<PageRow>[] => [
  { id: "job", label: t("job"), cell: ({ row }) => <JobCell row={row} /> },
  { id: "far", label: t("how far"), width: "260px", cell: ({ row }) => <HowFarCell row={row} /> },
  { id: "time", label: t("time"), width: "72px", cell: ({ row }) => <TimeCell row={row} /> },
];

// The groups in their order, each a heading row with its count; *ended* last.
export function groupsOf(rows: PageRow[], ended: PageRow[]): TableGroup<PageRow>[] {
  const now = GROUPS.map((group) => ({ id: group, label: GROUP_WORDS[group](), rows: rows.filter(({ row }) => row.group === group) }));
  return [...now, { id: "ended", label: t("ended"), rows: ended }]
    .filter((group) => group.rows.length > 0)
    .map((group) => ({
      key: group.id, className: "jobs-group " + group.id, rows: group.rows,
      head: <span class="field-cap">{group.label} · <span class="mono">{group.rows.length}</span></span>,
    }));
}

// The asked row, brought into view once it is drawn.
function useScrolledTo(picked: string | null) {
  const box = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    if (picked) box.current?.querySelector(".jstrip.picked")?.scrollIntoView({ block: "nearest" });
  }, [picked]);
  return box;
}

type JobsTableProps = { groups: TableGroup<PageRow>[]; picked: string | null; onPick: (key: string) => void };

export function JobsTable({ groups, picked, onPick }: JobsTableProps): JSX.Element {
  const box = useScrolledTo(picked);
  const order = groups.flatMap((group) => group.rows.map(({ row }) => row.key));
  return (
    <DataTable<PageRow> label={t("jobs")} className="jobs-table" columns={columnsOf()} groups={groups} boxRef={box}
      keyOf={({ row }) => row.key} atOf={({ row }) => order.indexOf(row.key)} size="m"
      rowClass={({ row }) => "jstrip " + row.tone + (row.key === picked ? " picked" : "")}
      onRowClick={(_event, { row }) => onPick(row.key)}
      actionsLabel={t("what you can do")} actions={({ row, more }) => <RowButtons buttons={[...row.buttons, ...more]} />} />
  );
}
