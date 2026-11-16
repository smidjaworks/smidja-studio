// The jobs bar (TODO canvas 2026-11-15, 4B): everything that is running or waiting, in one place.
// The title bar's pill opens it; it is a rail as history is (ui/rail.tsx: a drawer over the page,
// or pinned beside it), and only one of the two is pinned at a time (app/activity.ts). Its rows
// are use_jobs.ts's, in four groups: what runs on a line or in another place, what this page is
// doing, what waits its turn on a line, and what waits for the person. What has ended is history's.

import type { JSX } from "preact";
import { t } from "../../lib/i18n.js";
import { EmptyState } from "../../ui/empty.js";
import { IconClock, IconRing } from "../../ui/icons.js";
import type { IconSize } from "../../ui/icons.js";
import { Rail } from "../../ui/rail.js";
import { GROUPS } from "./rows.js";
import type { JobRow, RowGroup } from "./rows.js";
import { JobStrip } from "./strip.js";

const GROUP_WORDS: Record<RowGroup, () => string> = {
  running: () => t("running"),
  here: () => t("here, on this page"),
  waiting: () => t("waiting on the line"),
  you: () => t("waits for you"),
};

type JobsBarProps = {
  rows: JobRow[];
  pinned: boolean;
  open?: boolean;
  onPin: () => void;
  onClose: () => void;
  onHistory: () => void;
};

function Group({ group, rows }: { group: RowGroup; rows: JobRow[] }): JSX.Element | null {
  if (rows.length === 0) return null;
  const label = GROUP_WORDS[group]();
  return (
    <section class={"jobs-group " + group} aria-label={label}>
      <div class="rl-day"><span>{label} · <span class="mono">{rows.length}</span></span><span class="rl-rule"></span></div>
      {rows.map((row) => <JobStrip key={row.key} row={row} />)}
    </section>
  );
}

// The pill's ring, empty: `IconRing`'s own class is the catalog's `.ring`, a filled disc.
const EmptyRing = ({ size }: { size?: IconSize }) => <IconRing className="jobs-ring" size={size} />;

export function JobsBar({ rows, pinned, open = true, onPin, onClose, onHistory }: JobsBarProps): JSX.Element | null {
  const words = { title: t("jobs"), label: t("running jobs"), close: t("close jobs"), pin: t("pin jobs beside the page"), unpin: t("unpin jobs") };
  return (
    <Rail words={words} pinned={pinned} open={open} className="jobs-bar" onPin={onPin} onClose={onClose}
      count={rows.length > 0 && <span class="rail-count mono">{rows.length}</span>}>
      {rows.length === 0
        ? <EmptyState inline className="rail-empty" icon={EmptyRing} title={t("nothing is running")}
          action={<button type="button" class="rl-open" onClick={onHistory}>{t("open history →")}</button>}>
          {t("What has ended is in history.")}</EmptyState>
        : <div class="rail-list jobs-list">
          {GROUPS.map((group) => <Group key={group} group={group} rows={rows.filter((row) => row.group === group)} />)}
        </div>}
      <div class="rail-foot">
        <IconClock size="sm" />
        <span>{t("what ended is in history")}</span>
      </div>
    </Rail>
  );
}
