// A calendar of days, one cell each, in weeks like GitHub's contribution graph: the more that
// happened on a day, the stronger its cell. It knows nothing about projects; it is handed
// `days` ([{date: "YYYY-MM-DD", total}], quiet days left out) and tells which cell was picked.

import type { JSX } from "preact";
import { useEffect, useRef } from "../vendor/hooks.module.js";
import { pad } from "../lib/format.js";
import { locale, t, tn, tw, w } from "../lib/i18n.js";

const LEVELS = 4;

// A day with something in it; `kinds` counts it by event kind.
export type ActivityDay = { date: string; total: number; kinds?: Record<string, number> };
type DayCell = { date: string; total: number } | null;
type WeekColumn = { cells: DayCell[]; label: string };
// [group, count], as the bar draws them.
export type KindTotal = [string, number];

// Local dates, since a day is the user's: Date.parse("2026-10-20") would be UTC midnight.
export function isoDay(date: Date): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function parseDay(text: string): Date {
  const [year, month, day] = text.split("-").map(Number);
  return new Date(year, month - 1, day);
}

// "Mon, Oct 20": a cell's day, as the page's language writes it.
export function dayLabel(text: string): string {
  return parseDay(text).toLocaleDateString(locale, { weekday: "short", day: "numeric", month: "short" });
}

// "Oct": the month a week column starts, as the page's language writes it.
const monthLabel = (date: Date): string => date.toLocaleDateString(locale, { month: "short" });

// The `weeks` newest weeks ending with the one holding `today`, Sunday first; days after
// today are null, so the last column stops where the data does.
function buildWeeks(days: ReadonlyArray<ActivityDay>, weeks: number, today: Date = new Date()): WeekColumn[] {
  const byDate = new Map(days.map((day) => [day.date, day]));
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate() - today.getDay() - (weeks - 1) * 7);
  const last = isoDay(today);
  let lastMonth = -1;
  return Array.from({ length: weeks }, (_, week) => {
    const first = new Date(start.getFullYear(), start.getMonth(), start.getDate() + week * 7);
    const cells = Array.from({ length: 7 }, (_, weekday): DayCell => {
      const date = isoDay(new Date(first.getFullYear(), first.getMonth(), first.getDate() + weekday));
      if (date > last) return null;
      return { date, total: byDate.get(date)?.total || 0 };
    });
    const month = first.getMonth();
    const label = month !== lastMonth && first.getDate() <= 7 ? monthLabel(first) : "";
    if (label) lastMonth = month;
    return { cells, label };
  });
}

// Total, the run of days up to today (or yesterday, while today is still quiet), the busiest day.
export function activityStats(days: ReadonlyArray<ActivityDay>, today: Date = new Date()) {
  const byDate = new Map(days.map((day) => [day.date, day.total]));
  const total = days.reduce((sum, day) => sum + day.total, 0);
  const busiest = days.reduce<ActivityDay | null>((best, day) => (day.total > (best?.total || 0) ? day : best), null);
  let streak = 0;
  const cursor = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  if (!byDate.has(isoDay(cursor))) cursor.setDate(cursor.getDate() - 1);
  while (byDate.has(isoDay(cursor))) {
    streak += 1;
    cursor.setDate(cursor.getDate() - 1);
  }
  return { total, streak, busiest };
}

function level(total: number, max: number): number {
  return total <= 0 ? 0 : Math.max(1, Math.ceil((LEVELS * total) / max));
}

// The event kinds the bar tells apart, each by the colour it keeps (style.css, .activity-bar);
// the build half's steps count as one, and anything else as "other".
const BAR_GROUPS: Record<string, string> = {
  rendered: "rendered",
  kept: "kept",
  prompts: "prompts",
  described: "described",
  built: "build",
  picked: "build",
  cutout: "build",
  packed: "build",
  animated: "build",
  composed: "build",
};

// The groups as the legend says them.
const KIND_WORDS: Record<string, string> = {
  rendered: w("rendered"), kept: w("kept"), prompts: w("prompts"), described: w("described"), build: w("build"), other: w("other"),
};

// The count by kind over `days` ({kinds: {kind: n}}), grouped as the bar shows them: largest
// first, "other" last. A kind count object works too, for a single day.
export function kindTotals(days: ReadonlyArray<{ kinds?: Record<string, number> }> | Record<string, number>): KindTotal[] {
  const sums = new Map<string, number>();
  const list = Array.isArray(days) ? days : [{ kinds: days as Record<string, number> }];
  for (const day of list) {
    for (const [kind, count] of Object.entries<number>(day.kinds || {})) {
      const group = BAR_GROUPS[kind] || "other";
      sums.set(group, (sums.get(group) || 0) + count);
    }
  }
  return [...sums.entries()].sort((a, b) => Number(a[0] === "other") - Number(b[0] === "other") || b[1] - a[1]);
}

// indexed  colour by place, not by kind: the first three ak-i0…ak-i2, an "other" last grey (ak-irest)
//          (groups that are not event kinds: providers, uses)
// format   how a count reads (countText for tokens)
// legend   false where something beside the bar names its colours already (the usage table's rows)
type KindBarProps = { kinds: KindTotal[]; label?: string; indexed?: boolean; format?: (count: number) => string; legend?: boolean };

// A bar split by how much of each kind, with its legend. `kinds` is `kindTotals`' answer.
export function KindBar({ kinds, label = t("Events by kind"), indexed = false, format = String, legend = true }: KindBarProps): JSX.Element {
  const colour = (kind: string, index: number): string => (!indexed ? "ak-" + kind : kind === "other" ? "ak-irest" : "ak-i" + index);
  // Indexed groups are names of their own (a provider's), but for the "other" the page added.
  const said = (kind: string): string => (kind === "other" || !indexed ? tw(KIND_WORDS[kind] ?? kind) : kind);
  return (
    <div class="activity-kinds stack gap-8" role="img"
      aria-label={label + ": " + kinds.map(([kind, count]) => `${format(count)} ${said(kind)}`).join(", ")}>
      <div class="activity-bar">
        {kinds.map(([kind, count], index) => <span key={kind} class={colour(kind, index)} style={"flex-grow:" + count}></span>)}
      </div>
      {legend && <div class="activity-key">
        {kinds.map(([kind, count], index) => <span key={kind}><i class={colour(kind, index)}></i><b>{format(count)}</b>{said(kind)}</span>)}
      </div>}
    </div>
  );
}

type WeekProps = {
  column: WeekColumn;
  max: number;
  selected: string | null;
  onPick?: ((date: string | null) => void) | null;
  counted: (total: number) => string;
};

// One week's column of days; a day after today is an empty cell.
function ActivityWeek({ column, max, selected, onPick, counted }: WeekProps): JSX.Element {
  return (
    <div class="activity-week">
      {column.cells.map((cell, weekday) => {
        if (!cell) return <span class="activity-cell none" key={weekday}></span>;
        const isOn = cell.date === selected;
        return (
          <button type="button" key={weekday} class={"activity-cell l" + level(cell.total, max) + (isOn ? " on" : "")}
            aria-pressed={isOn} aria-label={`${counted(cell.total)}, ${dayLabel(cell.date)}`}
            title={`${counted(cell.total)}, ${dayLabel(cell.date)}`}
            onClick={() => onPick && onPick(isOn ? null : cell.date)}></button>
        );
      })}
    </div>
  );
}

type ActivityGridProps = {
  days: ReadonlyArray<ActivityDay>;
  weeks?: number;
  selected?: string | null;
  onPick?: ((date: string | null) => void) | null;
  label?: string;
  counted?: (total: number) => string;
};

const events = (total: number): string => tn(total, "{n} event", "{n} events");

// `counted(total)` is how a day's total reads ("3 events"); `selected` is the picked day (or null); `onPick(date)` gets the day, or null when the
// picked one is clicked again.
export function ActivityGrid({ days, weeks = 26, selected = null, onPick, label = t("Activity by day"), counted = events }: ActivityGridProps): JSX.Element {
  const columns = buildWeeks(days, weeks);
  // Narrower than the calendar, it scrolls: start at the newest week, not the oldest.
  const scroller = useRef<HTMLDivElement | null>(null);
  useEffect(() => { if (scroller.current) scroller.current.scrollLeft = scroller.current.scrollWidth; }, [days, weeks]);
  const max = days.reduce((most, day) => Math.max(most, day.total), 0) || 1;
  return (
    <div class="activity" role="group" aria-label={label}>
      <div class="activity-scroll" ref={scroller}>
        <div class="activity-months" aria-hidden="true">
          {columns.map((column, week) => <span key={week}>{column.label}</span>)}
        </div>
        <div class="activity-grid">
          {columns.map((column, week) => <ActivityWeek key={week} column={column} max={max} selected={selected} onPick={onPick} counted={counted} />)}
        </div>
      </div>
      <div class="activity-legend" aria-hidden="true">
        {t("less")} {Array.from({ length: LEVELS + 1 }, (_, shade) => <i class={"activity-cell l" + shade} key={shade}></i>)} {t("more")}
      </div>
    </div>
  );
}
