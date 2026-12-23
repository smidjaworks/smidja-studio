// The history rail (the page says *history*; the code, the preference and the server's events
// keep the name activity): a timeline of what this project has done -- prompts
// saved, batches rendered, images kept -- read from the server's
// /events.json, grouped by day. It holds only what has ended: what runs now is the jobs page's
// (panels/jobs/). The counters double as the filter, a render row shows thumbnails
// and expands to its parameters, and a click jumps back to the stage that
// produced it. It is closed until asked for: the title bar's history button opens
// it over the stage (the shared Drawer), and a pin docks it beside the stage instead.
// How each kind is drawn is shapes.ts; the rows are rows.tsx.

import type { JSX } from "preact";
import { useEffect, useMemo, useRef, useState } from "../../vendor/hooks.module.js";
import { BatchView } from "./batchview.js";
import type { BatchEvent } from "./batchview.js";
import { IconActivity, IconClock } from "../../ui/icons.js";
import { Rail } from "../../ui/rail.js";
import { Segmented } from "../../ui/toggles.js";
import { EmptyState } from "../../ui/empty.js";
import { FILTERS, countsOf, groupsByDay, inFilter } from "./shapes.js";
import type { ActivityEvent, Counts, DayGroup, Shape } from "./shapes.js";
import { EventRow } from "./rows.js";
import { t, tw } from "../../lib/i18n.js";

type ActivityRailProps = {
  events: ActivityEvent[];
  onReread: () => void;
  pinned: boolean;
  open?: boolean;
  onPin: () => void;
  onClose: () => void;
  onJump: (stage: string) => void;
};

// `onShown()` each time `isShowing` turns true after the first render.
function useReopened(isShowing: boolean, onShown: () => void): void {
  const wasShowing = useRef(isShowing);
  useEffect(() => {
    if (isShowing && !wasShowing.current) onShown();
    wasShowing.current = isShowing;
  }, [isShowing]);
}

// The rail's state: the events (read while it shows), the filter, the row expanded, the batch
// open, and what a click on a row does.
function useActivity({ events, onReread, pinned, open = true, onJump }: ActivityRailProps) {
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
  // The shell's events; opened again, they are read again for what happened meanwhile.
  useReopened(isShowing, onReread);
  useEffect(() => { if (!isShowing) setBatch(null); }, [isShowing]);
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
    <Segmented className="rl-filter" label={t("filter history")} value={filter} onChange={onFilter}
      options={FILTERS.map((each) => ({ value: each.id, className: "rl-count", label: <>
        <span class={"mono" + (each.id === "kept" ? " ok" : "")}>{counts[each.id]}</span>
        <span>{tw(each.label)}</span></> }))} />
  );
}

type RailBodyProps = { activity: ReturnType<typeof useActivity>; onJump: (stage: string) => void };

// The filter, the days' events (or how to start), and the open batch.
function RailBody({ activity, onJump }: RailBodyProps): JSX.Element {
  const { events, filter, batch } = activity;
  const shown = events.filter((event) => inFilter(event, filter));
  return (
    <>
      {events.length > 0 && <FilterCounts counts={activity.counts} filter={filter} onFilter={activity.setFilter} />}
      {events.length === 0
        ? <EmptyState inline className="rail-empty" icon={IconActivity} title={t("nothing yet")}
          action={<button type="button" class="rl-open" onClick={() => onJump("prompts")}>{t("start with prompts →")}</button>}>
          {t("Write prompts, render a batch or keep an image and each step lands here, newest first.")}</EmptyState>
        : <div class="rail-list">
          {shown.length === 0 && <EmptyState inline className="rail-empty" icon={IconActivity}
            title={t("no {what} yet", { what: tw(FILTERS.find((each) => each.id === filter)?.label ?? "") })} />}
          <DayList groups={groupsByDay(shown)} expanded={activity.expanded} onExpand={activity.setExpanded} onActivate={activity.activate} />
        </div>}
      <div class="rail-foot">
        <IconClock size="sm" />
        <span>{t("this game's history · kept items live in assets")}</span>
      </div>
      {batch && <BatchView event={batch as BatchEvent} onClose={() => activity.setBatch(null)} />}
    </>
  );
}

// Pinned, it is a column of the page; otherwise the shared Drawer over the right edge, drawn all
// along and shown while `open`, so it slides away however it is closed (its ×, Escape, the scrim,
// a jump from a row): ui/rail.tsx.
export function ActivityRail(props: ActivityRailProps): JSX.Element | null {
  const { pinned, open = true, onPin, onClose, onJump } = props;
  const activity = useActivity(props);
  const { events } = activity;
  const words = { title: t("history"), label: t("recent history"), close: t("close history"), pin: t("pin history beside the page"), unpin: t("unpin history") };
  return (
    <Rail words={words} pinned={pinned} open={open} onPin={onPin} onClose={onClose}
      count={events.length > 0 && <span class="rail-count mono">{events.length}</span>}>
      <RailBody activity={activity} onJump={onJump} />
    </Rail>
  );
}
