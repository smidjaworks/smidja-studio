// A job's cells in the jobs page's table (table.tsx), whatever the row stands for (rows.ts): a dot
// in its state's colour with what it is and where it is at, a bar while it runs with its count, how
// long it has run, and its buttons. A tracked job's count, time left and "nothing new" are
// progress_model.ts's words.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { clock, stripDetail } from "../../state/progress_model.js";
import type { JobRow, RowButton } from "./rows.js";

// How long the job's count has stood still, measured across draws.
function useIdleMs(done: number): number {
  const moved = useRef({ done, at: Date.now() });
  if (moved.current.done !== done) moved.current = { done, at: Date.now() };
  return Date.now() - moved.current.at;
}

// A row that counts its own time is drawn again each second while it shows.
function useSecondsSince(since: number | null): number | null {
  const [, tick] = useState(0);
  useEffect(() => {
    if (since === null) return undefined;
    const timer = setInterval(() => tick((count: number) => count + 1), 1000);
    return () => clearInterval(timer);
  }, [since]);
  return since === null ? null : Math.max(0, Date.now() - since);
}

function JobBar({ title, bar }: { title: string; bar: number | "moving" }): JSX.Element {
  const isKnown = bar !== "moving";
  return (
    <div class="jstrip-bar" role="progressbar" aria-label={title} aria-valuemin={0} aria-valuemax={100} aria-valuenow={isKnown ? bar : undefined}>
      <span class={"jstrip-fill" + (isKnown ? "" : " indeterminate")} style={isKnown ? `width: ${bar}%` : undefined}></span>
    </div>
  );
}

// What it is, with its dot, and under it where it is at (the line, the step, the place in line).
export function JobCell({ row }: { row: JobRow }): JSX.Element {
  return (
    <div class="jstrip-what">
      <span class="jdot"></span>
      <div class="jstrip-words">
        <span class="jstrip-title">{row.title}</span>
        {row.line && <span class="jstrip-line">{row.line}</span>}
      </div>
    </div>
  );
}

// How far it is: its bar while it runs, and its count and time left as the strip words them.
export function HowFarCell({ row }: { row: JobRow }): JSX.Element {
  const told = stripDetail(row.job, useIdleMs(row.job?.done ?? 0));
  return (
    <div class={"jstrip-far" + (told.slow ? " slow" : "")}>
      {row.bar !== null && <JobBar title={row.title} bar={row.bar} />}
      {told.detail && <span class="jstrip-detail mono">{told.detail}</span>}
    </div>
  );
}

// How long it has run: as its job says, or counted here from when it began.
export function TimeCell({ row }: { row: JobRow }): JSX.Element | null {
  const ran = useSecondsSince(row.since) ?? row.clockMs;
  return ran === null ? null : <span class="jstrip-time mono">{clock(ran)}</span>;
}

export function RowButtons({ buttons }: { buttons: RowButton[] }): JSX.Element {
  return <>{buttons.map((button) => (
    <button key={button.label} type="button" class={`btn ${button.look ?? "text"} small` + (button.isOpener ? " jstrip-open" : "")}
      title={button.title} aria-label={button.aria} disabled={button.isDisabled} onClick={button.onClick}>{button.label}</button>
  ))}</>;
}
