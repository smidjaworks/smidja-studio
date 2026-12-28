// The jobs page's table (TODO canvas 2026-12-19, JG): every job one row of a `DataTable`, grouped by
// the line it is on (render line, recipes line, other work) and then what ended, each group a
// heading row with its count, the work left on it and its pause (line_head.tsx). A row's columns:
// its state, its picture and what it is, its kind, where it was asked, which ComfyUI it runs on
// (while more than one is saved), how far, when it began, how long; its buttons behind ⋯. A click picks a row for the pane (`?job=<id>`, as a working toast's
// *jobs →* names one): it is lit and scrolled to.

import type { JSX } from "preact";
import { useScrolledTo } from "../../lib/hooks.js";
import { timeText } from "../../lib/format.js";
import { t } from "../../lib/i18n.js";
import { DataTable } from "../../ui/data_table.js";
import type { Column, TableGroup } from "../../ui/data_table.js";
import { HowFarCell, JobCell, RowMenu, StateCell, TimeCell } from "./cells.js";
import { LINES, beganOf, entryOf, fromOf, hostOf, kindOf, picturesOf, tookOf } from "./facts.js";
import type { LineId, PageRow } from "./facts.js";
import { isEffectWork, isVoiceWork } from "../../state/progress_model.js";
import type { RenderEntry } from "../../state/progress_model.js";
import { IconAudio, IconMic } from "../../ui/icons.js";
import { LineHead } from "./line_head.js";
import { stateOf } from "./states.js";
import { useSavedServices } from "../../state/saved_services.js";
import type { SavedServices } from "../../state/saved_services.js";

const hostColumn = (saved: SavedServices): Column<PageRow> =>
  ({ id: "host", label: t("runs on"), width: "120px", cell: (page) => <span class="hint">{hostOf(page, saved)?.name}</span> });

// What stands where a picture would, for work that makes none.
const markOf = (entry: RenderEntry | null) => (isEffectWork(entry) ? IconAudio : isVoiceWork(entry) ? IconMic : null);

// Its columns, worded when drawn.
const columnsOf = (saved: SavedServices): Column<PageRow>[] => [
  { id: "state", label: t("state"), width: "104px", cell: ({ row }) => <StateCell row={row} /> },
  { id: "job", label: t("job"), cell: (page) => <JobCell row={page.row} picture={picturesOf(page)[0] ?? null} again={page.again} mark={markOf(entryOf(page))} /> },
  { id: "kind", label: t("kind"), width: "86px", cell: (page) => <span class="hint">{kindOf(page)}</span> },
  { id: "from", label: t("from"), width: "150px", cell: (page) => <span class="hint">{fromOf(page)}</span> },
  ...(saved.hosts.length > 1 ? [hostColumn(saved)] : []),
  { id: "far", label: t("how far"), width: "170px", cell: ({ row }) => <HowFarCell row={row} /> },
  { id: "began", label: t("began"), width: "60px", cell: (page) => <span class="jstrip-time mono">{timeText(beganOf(page))}</span> },
  { id: "time", label: t("time"), width: "52px", className: "jobs-time", cell: (page) => <TimeCell row={page.row} took={tookOf(page)} /> },
];

const lineOf = ({ row }: PageRow, isEnded: boolean): LineId => (isEnded ? "ended" : row.kind);

// The lines in their order, each a heading row; *ended* last, and a line with no rows left out.
export function groupsOf(rows: PageRow[], ended: PageRow[]): TableGroup<PageRow>[] {
  const all = [...rows.map((page) => ({ page, line: lineOf(page, false) })), ...ended.map((page) => ({ page, line: lineOf(page, true) }))];
  return LINES.map((line) => ({ line, rows: all.filter((each) => each.line === line).map(({ page }) => page) }))
    .filter((group) => group.rows.length > 0)
    .map(({ line, rows: lineRows }) => ({
      key: line, className: "jobs-group " + line, rows: lineRows,
      head: <LineHead line={line} count={lineRows.length} isWaitingForYou={lineRows.some(({ row }) => stateOf(row) === "you")} />,
    }));
}

type JobsTableProps = { groups: TableGroup<PageRow>[]; picked: string | null; onPick: (key: string) => void };

export function JobsTable({ groups, picked, onPick }: JobsTableProps): JSX.Element {
  const box = useScrolledTo(".jstrip.picked", picked);
  const saved = useSavedServices();
  const order = groups.flatMap((group) => group.rows.map(({ row }) => row.key));
  return (
    <DataTable<PageRow> label={t("jobs")} className={"jobs-table" + (saved.hosts.length > 1 ? " with-host" : "")} columns={columnsOf(saved)} groups={groups} boxRef={box}
      keyOf={({ row }) => row.key} atOf={({ row }) => order.indexOf(row.key)} size="m"
      rowClass={({ row }) => `jstrip ${row.tone} at-${row.group}` + (row.key === picked ? " picked" : "")}
      onRowClick={(_event, { row }) => onPick(row.key)}
      actionsLabel={t("what you can do")} actions={({ row, more }) => <RowMenu buttons={[...row.buttons, ...more]} />} />
  );
}
