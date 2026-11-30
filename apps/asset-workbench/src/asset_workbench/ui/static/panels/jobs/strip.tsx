// A job's strip, the one row the jobs bar draws for whatever runs or waits (rows.ts): a dot in its
// state's colour and what it is, how long it has run, a bar while it runs, where it is at, and its
// buttons. A tracked job's count, time left and "nothing new" are progress_model.ts's words.
// On the jobs page (page.tsx) a strip is picked to be shown in full: `onPick` makes its title a
// button over the whole strip (its own buttons stay above it), `isPicked` lights its border.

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

function StripBar({ title, bar }: { title: string; bar: number | "moving" }): JSX.Element {
  const isKnown = bar !== "moving";
  return (
    <div class="jstrip-bar" role="progressbar" aria-label={title} aria-valuemin={0} aria-valuemax={100} aria-valuenow={isKnown ? bar : undefined}>
      <span class={"jstrip-fill" + (isKnown ? "" : " indeterminate")} style={isKnown ? `width: ${bar}%` : undefined}></span>
    </div>
  );
}

function StripButton({ button }: { button: RowButton }): JSX.Element {
  return (
    <button type="button" class={`btn ${button.look ?? "text"} small` + (button.isOpener ? " jstrip-open" : "")} title={button.title}
      aria-label={button.aria} disabled={button.isDisabled} onClick={button.onClick}>{button.label}</button>
  );
}

type StripTitleProps = { title: string; isPicked: boolean; onPick?: (() => void) | null };

// Its title: on the jobs page, the button that picks it.
function StripTitle({ title, isPicked, onPick }: StripTitleProps): JSX.Element {
  if (!onPick) return <span class="jstrip-title">{title}</span>;
  return <button type="button" class="jstrip-title jstrip-pick" aria-pressed={isPicked} onClick={onPick}>{title}</button>;
}

type JobStripProps = { row: JobRow; isPicked?: boolean; onPick?: (() => void) | null };

export function JobStrip({ row, isPicked = false, onPick = null }: JobStripProps): JSX.Element {
  const told = stripDetail(row.job, useIdleMs(row.job?.done ?? 0));
  const detail = [row.line, told.detail].filter(Boolean).join(" · ");
  const ran = useSecondsSince(row.since) ?? row.clockMs;
  const classes = "jstrip " + row.tone + (told.slow ? " slow" : "") + (onPick ? " pickable" : "") + (isPicked ? " picked" : "");
  return (
    <div class={classes} role="status">
      <div class="jstrip-row">
        <span class="jdot"></span>
        <StripTitle title={row.title} isPicked={isPicked} onPick={onPick} />
        <span class="grow"></span>
        {ran !== null && <span class="jstrip-time mono">{clock(ran)}</span>}
      </div>
      {row.bar !== null && <StripBar title={row.title} bar={row.bar} />}
      {detail && <div class="jstrip-detail mono">{detail}</div>}
      {row.buttons.length > 0 && <div class="jstrip-acts">
        {row.buttons.map((button) => <StripButton key={button.label} button={button} />)}
      </div>}
    </div>
  );
}
