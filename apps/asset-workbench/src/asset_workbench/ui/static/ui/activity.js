"use strict";

// A calendar of days, one cell each, in weeks like GitHub's contribution graph: the more that
// happened on a day, the stronger its cell. It knows nothing about projects; it is handed
// `days` ([{date: "YYYY-MM-DD", total}], quiet days left out) and tells which cell was picked.

import { useEffect, useRef } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { pad, plural } from "../lib/format.js";
import { t } from "../lib/i18n.js";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const LEVELS = 4;

// Local dates, since a day is the user's: Date.parse("2026-10-20") would be UTC midnight.
export function isoDay(date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function parseDay(text) {
  const [y, m, d] = text.split("-").map(Number);
  return new Date(y, m - 1, d);
}

export function dayLabel(text) {
  const date = parseDay(text);
  const weekday = date.toLocaleDateString("en-US", { weekday: "short" });
  return `${weekday} ${date.getDate()} ${MONTHS[date.getMonth()]}`;
}

// The `weeks` newest weeks ending with the one holding `today`, Sunday first; days after
// today are null, so the last column stops where the data does.
export function buildWeeks(days, weeks, today = new Date()) {
  const byDate = new Map(days.map((d) => [d.date, d]));
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate() - today.getDay() - (weeks - 1) * 7);
  const last = isoDay(today);
  let lastMonth = -1;
  return Array.from({ length: weeks }, (_, w) => {
    const first = new Date(start.getFullYear(), start.getMonth(), start.getDate() + w * 7);
    const cells = Array.from({ length: 7 }, (_, d) => {
      const date = isoDay(new Date(first.getFullYear(), first.getMonth(), first.getDate() + d));
      if (date > last) return null;
      return { date, total: byDate.get(date)?.total || 0 };
    });
    const month = first.getMonth();
    const label = month !== lastMonth && first.getDate() <= 7 ? MONTHS[month] : "";
    if (label) lastMonth = month;
    return { cells, label };
  });
}

// Total, the run of days up to today (or yesterday, while today is still quiet), the busiest day.
export function activityStats(days, today = new Date()) {
  const byDate = new Map(days.map((d) => [d.date, d.total]));
  const total = days.reduce((sum, d) => sum + d.total, 0);
  const busiest = days.reduce((best, d) => (d.total > (best?.total || 0) ? d : best), null);
  let streak = 0;
  const cursor = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  if (!byDate.has(isoDay(cursor))) cursor.setDate(cursor.getDate() - 1);
  while (byDate.has(isoDay(cursor))) {
    streak += 1;
    cursor.setDate(cursor.getDate() - 1);
  }
  return { total, streak, busiest };
}

function level(total, max) {
  return total <= 0 ? 0 : Math.max(1, Math.ceil((LEVELS * total) / max));
}

// The event kinds the bar tells apart, each by the colour it keeps (style.css, .activity-bar);
// the build half's steps count as one, and anything else as "other".
const BAR_GROUPS = {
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

// The count by kind over `days` ({kinds: {kind: n}}), grouped as the bar shows them: largest
// first, "other" last. A kind count object works too, for a single day.
export function kindTotals(days) {
  const sums = new Map();
  for (const day of Array.isArray(days) ? days : [{ kinds: days }]) {
    for (const [kind, n] of Object.entries(day.kinds || {})) {
      const group = BAR_GROUPS[kind] || "other";
      sums.set(group, (sums.get(group) || 0) + n);
    }
  }
  return [...sums.entries()].sort((a, b) => (a[0] === "other") - (b[0] === "other") || b[1] - a[1]);
}

// A bar split by how much of each kind, with its legend. `kinds` is `kindTotals`' answer.
export function KindBar({ kinds, label = t("Events by kind") }) {
  return html`<div class="activity-kinds" role="img"
    aria-label=${label + ": " + kinds.map(([kind, n]) => `${n} ${kind}`).join(", ")}>
    <div class="activity-bar">
      ${kinds.map(([kind, n]) => html`<span key=${kind} class=${"ak-" + kind} style=${"flex-grow:" + n}></span>`)}
    </div>
    <div class="activity-key">
      ${kinds.map(([kind, n]) => html`<span key=${kind}><i class=${"ak-" + kind}></i><b>${n}</b>${kind}</span>`)}
    </div>
  </div>`;
}

// `selected` is the picked day (or null); `onPick(date)` gets the day, or null when the
// picked one is clicked again.
export function ActivityGrid({ days, weeks = 26, selected = null, onPick, label = t("Activity by day") }) {
  const columns = buildWeeks(days, weeks);
  // Narrower than the calendar, it scrolls: start at the newest week, not the oldest.
  const scroller = useRef(null);
  useEffect(() => { if (scroller.current) scroller.current.scrollLeft = scroller.current.scrollWidth; }, [days, weeks]);
  const max = days.reduce((m, d) => Math.max(m, d.total), 0) || 1;
  return html`<div class="activity" role="group" aria-label=${label}>
    <div class="activity-scroll" ref=${scroller}>
      <div class="activity-months" aria-hidden="true">
        ${columns.map((col, i) => html`<span key=${i}>${col.label}</span>`)}
      </div>
      <div class="activity-grid">
        ${columns.map((col, i) => html`<div class="activity-week" key=${i}>
          ${col.cells.map((cell, d) => {
            if (!cell) return html`<span class="activity-cell none" key=${d}></span>`;
            const on = cell.date === selected;
            return html`<button type="button" key=${d} class=${"activity-cell l" + level(cell.total, max) + (on ? " on" : "")}
              aria-pressed=${on} aria-label=${`${cell.total} events, ${dayLabel(cell.date)}`}
              title=${`${plural(cell.total, "event")}, ${dayLabel(cell.date)}`}
              onClick=${() => onPick && onPick(on ? null : cell.date)}></button>`;
          })}
        </div>`)}
      </div>
    </div>
    <div class="activity-legend" aria-hidden="true">
      Less ${Array.from({ length: LEVELS + 1 }, (_, l) => html`<i class=${"activity-cell l" + l} key=${l}></i>`)} More
    </div>
  </div>`;
}
