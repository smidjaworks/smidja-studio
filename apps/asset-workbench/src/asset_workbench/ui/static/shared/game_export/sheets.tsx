// The sheets tab of the game export: which ones are asked for, the list of them, and the first held back.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { t, tw, w } from "../../lib/i18n.js";
import { EmptyState } from "../../ui/empty.js";
import { IconChecklist } from "../../ui/icons.js";
import { PaneBar } from "../../ui/two_pane.js";
import { Check, checkedOf, counted, Segmented } from "../../ui/toggles.js";
import { FollowsMark } from "../variation_parts.js";
import { Avatar } from "../catalog_status.js";
import { noteOf, stateOf } from "../game_words.js";
import { WHICH } from "./options.js";
import type { Plan, SheetRow } from "./options.js";
import { HeldLine, inGameOf, ListWaits, readyLine } from "./rows.js";
import type { Exporting } from "./use_export.js";

// Why the plan is empty, by which sheets were asked for: a status is set by hand, so slots that
// have their frame set and were never approved are the usual cause.
const EMPTY: Record<string, string> = {
  approved: w("No animation made from a frame set is approved yet. Set one to approved in the coverage matrix, or choose “+ to review” or “all”."),
  review: w("No animation made from a frame set is approved or to review. Set its status in the coverage matrix, or choose “all”."),
  all: w("No animation is linked to a frame set yet. Link one in the coverage matrix."),
};

// The "which sheets" choices, each with how many sheets it would list once the plan has said.
const whichChoices = (plan: Plan | null): Segment[] => WHICH.map(([id, label]) => [id, plan
  ? counted(tw(label), plan.which_counts[id as keyof Plan["which_counts"]]) : tw(label)]);

// The list's filter: which sheets, with their counts, how many are ready and held back, and the drift hold.
function WhichBar({ exporting }: { exporting: Exporting }): JSX.Element {
  const { options, set, plan } = exporting;
  return (
    <PaneBar>
      <Segmented label={t("which sheets")} value={options.which} options={whichChoices(plan)} onChange={(which) => set({ which })} />
      <span class="hint">{plan && plan.rows.length > 0 ? readyLine(plan.rows) : ""}</span>
      <span class="grow"></span>
      <Check label={t("hold back sets whose height drifts")} checked={options.hold_drift}
        onChange={(e) => set({ hold_drift: checkedOf(e) })} />
    </PaneBar>
  );
}

export function SheetsTab({ exporting }: { exporting: Exporting }): JSX.Element {
  return <><WhichBar exporting={exporting} /><SheetList exporting={exporting} /></>;
}

// The rows, or reading, or the empty state where the list would be; under them the first held back.
function SheetList({ exporting }: { exporting: Exporting }): JSX.Element {
  const { plan, options, ticks } = exporting;
  if (plan === null) return <ListWaits />;
  if (plan.rows.length === 0) {
    return <div class="game-list-empty"><EmptyState inline icon={IconChecklist} title={options.which === "all" ? t("nothing to export yet") : t("nothing at this status")}>
      {tw(EMPTY[options.which] || EMPTY.all)}</EmptyState></div>;
  }
  const held = plan.rows.filter((row) => !row.on && row.exportable && !(row.animation_id in ticks));
  return (
    <>
      <SheetTable rows={plan.rows} isTicked={exporting.isTicked} onTick={exporting.tick} />
      <HeldLine held={held.map((row) => ({ name: row.id, why: noteOf(row) }))} />
    </>
  );
}

type SheetTableProps = { rows: SheetRow[]; isTicked: (row: SheetRow) => boolean; onTick: (row: SheetRow, isOn: boolean) => void };

function SheetTable({ rows, isTicked, onTick }: SheetTableProps): JSX.Element {
  return (
    <div class="game-table-wrap"><table class="game-table" aria-label={t("sheets to export")}>
      <thead><tr><th></th><th></th><th>{t("id")}</th><th>{t("files")}</th><th>{t("size")}</th><th>{t("in the game")}</th><th>{t("state")}</th></tr></thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.animation_id}>
            <td><Check ariaLabel={t("export {id}", { id: row.id })} checked={isTicked(row)} disabled={!row.exportable}
              onChange={(e) => onTick(row, checkedOf(e))} /></td>
            <td>{row.portrait && <Avatar size="s" name={row.owner || row.id} src={api.library.thumbUrl(row.portrait, 64)} />}</td>
            <td class="mono">{row.id}<FollowsNote row={row} /></td>
            <td class="mono dim">{row.files.join(" ")}</td>
            <td class="mono">{row.size}</td>
            <td class="dim game-in">{inGameOf(row)}</td>
            <td><span class={"badge " + row.tone} title={noteOf(row)}>{stateOf(row)}</span></td>
          </tr>
        ))}
      </tbody>
    </table></div>
  );
}

// Which rows are the base's: a followed one written as a copy, a base row the variations follow.
function FollowsNote({ row }: { row: SheetRow }): JSX.Element | null {
  if (row.follows) return <FollowsMark label={t("the base's, copied")} />;
  if (!row.followed_by?.length) return null;
  const names = row.followed_by.map((one) => one.variation).join(", ");
  return <FollowsMark label={t("followed by {names}", { names })} />;
}
