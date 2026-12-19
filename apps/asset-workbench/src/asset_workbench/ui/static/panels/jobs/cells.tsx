// A job's cells in the jobs page's table (table.tsx), whatever the row stands for (rows.ts): its
// state as a dot and a word (states.ts), its first picture with what it is and where it is at, a
// bar while it runs with its count, how long it has run, and its buttons behind ⋯ (the pane has
// them as buttons). A tracked job's count, time left and "nothing new" are progress_model.ts's words.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import { clock, stripDetail } from "../../state/progress_model.js";
import { Thumb } from "../../shared/thumb.js";
import { IconMore } from "../../ui/icons.js";
import { MenuButton } from "../../ui/menus.js";
import { STATE_WORDS, stateOf } from "./states.js";
import type { AgainLine } from "./facts.js";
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

// Its state: the dot in the state's colour and its word.
export function StateCell({ row }: { row: JobRow }): JSX.Element {
  const state = stateOf(row);
  return <span class={"jobs-state " + state}><span class="jdot"></span>{STATE_WORDS[state]()}</span>;
}

// What a render asked again renders (TODO canvas 2026-12-19, 4): the asset it is one more of, its
// pipeline and its words, on one line cut at its end.
export function AgainWhat({ again }: { again: AgainLine }): JSX.Element {
  const said = [again.pipeline, again.words].filter(Boolean);
  return (
    <span class="jobs-again" title={said.join(" · ")}>
      {again.library && <Thumb src={api.library.thumbUrl(again.library, 64)} className="jobs-again-thumb" alt="" fallback="" />}
      <span class="hint jobs-again-words">{again.pipeline && <b>{again.pipeline}</b>}{said.length > 1 && " · "}{again.words}</span>
    </span>
  );
}

// What it is, with its first picture (none yet: an empty square), and under it where it is at
// (the line, the step, the place in line); a render asked again, what it renders.
export function JobCell({ row, picture, again = null }: { row: JobRow; picture: string | null; again?: AgainLine | null }): JSX.Element {
  return (
    <div class="jstrip-what">
      <Thumb src={picture ? api.generate.thumbUrl(picture, 64) : ""} className="jobs-thumb" />
      <div class="jstrip-words">
        <span class="jstrip-title">{row.title}</span>
        {row.line && <span class="jstrip-line">{row.line}</span>}
        {again && <AgainWhat again={again} />}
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

// How long it has run: as its job says, or counted here from when it began; an ended render, how
// long it took (`took`).
export function TimeCell({ row, took = null }: { row: JobRow; took?: number | null }): JSX.Element | null {
  const ran = useSecondsSince(row.since) ?? row.clockMs ?? took;
  return ran === null ? null : <span class="jstrip-time mono">{clock(ran)}</span>;
}

// The row's buttons as a menu behind ⋯; none for a row with nothing to do.
export function RowMenu({ buttons }: { buttons: RowButton[] }): JSX.Element | null {
  if (!buttons.length) return null;
  const items = buttons.map((button, at) => ({ id: String(at), label: button.label, desc: button.title, disabled: button.isDisabled }));
  return <MenuButton label={t("more")} icon={<IconMore size="md" />} items={items}
    onPick={(id) => buttons[Number(id)]?.onClick()} />;
}

export function RowButtons({ buttons }: { buttons: RowButton[] }): JSX.Element {
  return <>{buttons.map((button) => (
    <button key={button.label} type="button" class={`btn ${button.look ?? "text"} small` + (button.isOpener ? " jstrip-open" : "")}
      title={button.title} aria-label={button.aria} disabled={button.isDisabled} onClick={button.onClick}>{button.label}</button>
  ))}</>;
}
