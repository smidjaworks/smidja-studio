// The activity rail: a timeline of what this project has done -- prompts
// saved, batches rendered, images kept -- read from the server's
// /events.json, grouped by day. A job that is running now is pinned above the
// history, the counters double as the filter, a render row shows thumbnails
// and expands to its parameters, and a click jumps back to the stage that
// produced it. It is closed until asked for: the title bar's activity button opens
// it over the stage (the shared Drawer), and a pin docks it beside the stage instead.
// How each kind is drawn is shapes.ts; the rows are rows.tsx.

import type { JSX } from "preact";
import { useEffect, useMemo, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { BatchView } from "./batchview.js";
import type { BatchEvent } from "./batchview.js";
import { useLiveJob } from "../../state/progress.js";
import { IconActivity, IconArrowRight, IconClock, IconPin, IconX } from "../../ui/icons.js";
import { Segmented } from "../../ui/toggles.js";
import { EmptyState } from "../../ui/empty.js";
import { Drawer } from "../../ui/drawer.js";
import { FILTERS, countsOf, groupsByDay, inFilter } from "./shapes.js";
import type { ActivityEvent, Counts, DayGroup, Shape } from "./shapes.js";
import { EventRow, LiveCard } from "./rows.js";
import type { LiveJob } from "./rows.js";
import { t, tw } from "../../lib/i18n.js";

type ActivityRailProps = {
  version: number;
  pinned: boolean;
  open?: boolean;
  onPin: () => void;
  onClose: () => void;
  onJump: (stage: string) => void;
};

// The rail's state: the events (read while it shows), the filter, the row expanded, the batch
// open, and what a click on a row does.
function useActivity({ version, pinned, open = true, onJump }: ActivityRailProps) {
  const [events, setEvents] = useState<ActivityEvent[]>([]);
  // Only a rendered event with its images is opened as a batch (see activate).
  const [batch, setBatch] = useState<ActivityEvent | null>(null);
  const [filter, setFilter] = useState("all");
  const [expanded, setExpanded] = useState<string | null>(null);
  const isShowing = pinned || open;
  // A render row that recorded its images opens them; every other row (and
  // renders logged before ids were kept) jumps back to the stage as before.
  const activate = (event: ActivityEvent, shape: Shape): void => {
    if (event.kind === "rendered" && Array.isArray(event.image_ids)) setBatch(event);
    else if (shape.stage) onJump(shape.stage);
  };
  // Each opening starts as the last one did before the rail stayed drawn: every kind, nothing open.
  useEffect(() => {
    if (open && !pinned) { setFilter("all"); setExpanded(null); }
  }, [open, pinned]);
  // Closed, it reads nothing; opened again, it reads what happened meanwhile.
  useEffect(() => {
    if (!isShowing) { setBatch(null); return; }
    api.events().then((answer) => setEvents(answer.events)).catch(() => {});
  }, [version, isShowing]);
  const counts = useMemo(() => countsOf(events), [events]);
  return { events, batch, setBatch, filter, setFilter, expanded, setExpanded, activate, counts };
}

type DayListProps = { groups: DayGroup[]; expanded: string | null; onExpand: (key: string | null) => void; onActivate: (event: ActivityEvent, shape: Shape) => void };

function DayList({ groups, expanded, onExpand, onActivate }: DayListProps): JSX.Element {
  return (
    <>
      {groups.map((group) => <section key={group.day}>
        <div class="rl-day"><span>{group.day}</span><span class="rl-rule"></span></div>
        {group.events.map((event, index) => {
          const key = String(event.at) + event.kind + index;
          return <EventRow key={key} event={event}
            isLast={index === group.events.length - 1}
            isExpanded={expanded === key}
            onToggle={() => onExpand(expanded === key ? null : key)}
            onActivate={onActivate} />;
        })}
      </section>)}
    </>
  );
}

function FilterCounts({ counts, filter, onFilter }: { counts: Counts; filter: string; onFilter: (filter: string) => void }): JSX.Element {
  return (
    <Segmented className="rl-filter" label={t("filter activity")} value={filter} onChange={onFilter}
      options={FILTERS.map((each) => ({ value: each.id, className: "rl-count", label: <>
        <span class={"mono" + (each.id === "kept" ? " ok" : "")}>{counts[each.id]}</span>
        <span>{tw(each.label)}</span></> }))} />
  );
}

type RailBodyProps = { activity: ReturnType<typeof useActivity>; live: LiveJob | null; onCancel: () => void; onJump: (stage: string) => void };

// The filter, the job running now, the days' events (or how to start), and the open batch.
function RailBody({ activity, live, onCancel, onJump }: RailBodyProps): JSX.Element {
  const { events, filter, batch } = activity;
  const shown = events.filter((event) => inFilter(event, filter));
  return (
    <>
      {events.length > 0 && <FilterCounts counts={activity.counts} filter={filter} onFilter={activity.setFilter} />}
      {live && <LiveCard job={live} onCancel={onCancel} />}
      {events.length === 0
        ? <EmptyState inline className="rail-empty" icon={IconActivity} title={t("nothing yet")}
          action={<button class="rl-open" onClick={() => onJump("prompts")}>{t("start with prompts")} <IconArrowRight size="xs" /></button>}>
          {t("Write prompts, render a batch or keep an image and each step lands here, newest first.")}</EmptyState>
        : <div class="rail-list">
          {shown.length === 0 && <EmptyState inline className="rail-empty" icon={IconActivity}
            title={t("no {what} yet", { what: tw(FILTERS.find((each) => each.id === filter)?.label ?? "") })} />}
          <DayList groups={groupsByDay(shown)} expanded={activity.expanded} onExpand={activity.setExpanded} onActivate={activity.activate} />
        </div>}
      <div class="rail-foot">
        <IconClock size="sm" />
        <span>{t("this session · kept items live in assets")}</span>
      </div>
      {batch && <BatchView event={batch as BatchEvent} onClose={() => activity.setBatch(null)} />}
    </>
  );
}

function PinButton({ isPinned, onPin }: { isPinned: boolean; onPin: () => void }): JSX.Element {
  return (
    <button class={"icon-btn rail-pin" + (isPinned ? " on" : "")} aria-pressed={isPinned}
      title={isPinned ? t("unpin: show it only when opened") : t("pin beside the page")}
      aria-label={isPinned ? t("unpin activity") : t("pin activity beside the page")} onClick={onPin}>
      <IconPin size="md" filled={isPinned} /></button>
  );
}

// Pinned, it is a column of the page (`.rail.docked`). Otherwise it is the shared Drawer over the
// right edge, drawn all along and shown while `open`, so it slides away however it is closed (its
// ×, Escape, the scrim, a jump from a row). Opened, it takes focus, so the keyboard works at once.
export function ActivityRail(props: ActivityRailProps): JSX.Element | null {
  const { pinned, open = true, onPin, onClose, onJump } = props;
  const activity = useActivity(props);
  const { job: live, cancel } = useLiveJob();
  const { events } = activity;
  const count = events.length > 0 && <span class="rail-count mono">{events.length}</span>;
  const body = <RailBody activity={activity} live={live} onCancel={cancel} onJump={onJump} />;
  if (!pinned) {
    return (
      <Drawer open={open} scrim scrimCloses escape={false} autoFocus closeLabel={t("close activity")} className="rail rail-drawer"
        label={t("recent activity")} title={<><span class="rail-title">{t("activity")}</span>{count}</>} actions={<PinButton isPinned={pinned} onPin={onPin} />} onClose={onClose}>
        {body}
      </Drawer>
    );
  }
  return (
    <aside class="rail docked" aria-label={t("recent activity")}>
      <div class="rail-head">
        <span class="rail-title">{t("activity")}</span>
        {count}
        <span class="grow"></span>
        <PinButton isPinned={pinned} onPin={onPin} />
        <button class="icon-btn" title={t("close activity")} aria-label={t("close activity")} onClick={onClose}>
          <IconX size="md" /></button>
      </div>
      {body}
    </aside>
  );
}
