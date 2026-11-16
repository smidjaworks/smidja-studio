// What plays (sheet canvas 2026-11-03, S7): the whole animation as it plays, under the player and
// its Transport, above the strip. A Segmented in its head draws it as a *timeline* (a segment per
// played position, as wide as its time, the runs tinted and labelled, passes split by a dashed
// cut, an accent-warn playhead to drag, a peek on hover) or as *pictures* (a small picture per
// played position, each pass of a run in a tinted group, the playing one outlined and kept in
// view). The played numbers sit in the head as one mono line either way. It is drawn from the plan
// the server answers (order, durations, passes), so a run made, changed or taken off on the strip
// tints here as soon as the plan comes back.
//
// A click here moves the playhead; with the strip on *runs* (R2), a click on a run's segment or
// group also chooses that run, as a click on its outline on the strip does. Esc lets go of it
// (the editor's key).
//
// The scene draws it too (canvas MLVWGWDS26dGAm4NevsYAT, U2), from its plan's `animate`: no runs
// there, its pictures from its own `thumbOf`, and the positions it holds longer marked by `held`.

import type { JSX } from "preact";
import { Fragment } from "preact";
import { useEffect, useRef, useState } from "../../../vendor/hooks.module.js";
import { usePref } from "../../../lib/prefs.js";
import { Segmented } from "../../../ui/toggles.js";
import { t, tw, w } from "../../../lib/i18n.js";
import { Thumb } from "../../../shared/thumb.js";

type Run = { from: number; to: number; times: number };
type Plan = { order: number[]; effective: number[]; passes?: (number[] | null)[] };
// A stretch of played positions: one pass of a run, or one position outside runs (run and pass
// null). Positions inclusive.
type Stretch = { run: number | null; pass: number | null; from: number; to: number };

const VIEWS: [string, string][] = [["timeline", w("timeline")], ["pictures", w("pictures")]];
const runLabel = (run: Run) => {
  const frames = run.from === run.to ? `${run.from + 1}` : `${run.from + 1} – ${run.to + 1}`;
  return run.times === 0 ? `${frames} until` : `${frames} ×${run.times}`;
};

function stretches(passes: Plan["passes"], count: number): Stretch[] {
  const out: Stretch[] = [];
  for (let p = 0; p < count; p++) {
    const where = passes && passes[p];
    const last = out[out.length - 1];
    if (where && last && last.run === where[0] && last.pass === where[1] && last.to === p - 1) last.to = p;
    else out.push({ run: where ? where[0] : null, pass: where ? where[1] : null, from: p, to: p });
  }
  return out;
}

// What both drawings share.
type Shared = {
  order: number[];
  parts: Stretch[];
  runs: Run[];
  now: number;
  chosen: (run: Run | null | undefined) => boolean;
  pickedFrames: Set<number> | null;
  hit: (position: number) => void;
  thumbOf: (frame: number) => string;
  held: (position: number) => boolean;
};

type PlayedSequenceProps = {
  plan: Plan;
  position: number;
  onSeek: (position: number) => void;
  // A frame's small picture (96 px), by what `plan.order` names.
  thumbOf: (frame: number) => string;
  runs?: Run[];
  selected?: number | null;
  picking?: { from: number; to: number } | null;
  base?: number[];
  mode?: string;
  onChooseRun?: (from: number) => void;
  // Whether a played position is held longer than it would play (the scene's holds).
  held?: (position: number) => boolean;
};

const NO_RUNS: Run[] = [];

export function PlayedSequence({
  plan, position, onSeek, thumbOf, runs = NO_RUNS, selected = null, picking = null, base = [], mode = "frames",
  onChooseRun = () => {}, held = () => false,
}: PlayedSequenceProps): JSX.Element {
  const [view, setView] = usePref("animate.what_plays", "timeline", { valid: (x: unknown) => VIEWS.some(([id]) => id === x), scope: "global" });
  const order = plan.order;
  const durations = plan.effective;
  const passes = plan.passes || [];
  const now = Math.min(position, order.length - 1);
  const starts: number[] = [];
  let total = 0;
  for (const ms of durations) { starts.push(total); total += ms; }
  const runOf = (p: number) => { const where = passes[p]; return where ? runs[where[0]] : null; };
  // The frames being picked for a run on the strip (runs mode): dashed here too, until it is made.
  const pickedFrames = picking ? new Set(base.slice(base.indexOf(picking.from), base.indexOf(picking.to) + 1)) : null;
  // A click jumps there; on runs, one on a run also chooses it.
  const hit = (p: number) => {
    onSeek(p);
    const run = runOf(p);
    if (mode === "runs" && run) onChooseRun(run.from);
  };
  const shared: Shared = {
    order, parts: stretches(passes, order.length), runs, now, pickedFrames, hit, thumbOf, held,
    chosen: (run) => !!run && run.from === selected,
  };

  return (
    <div class="seq" role="group" aria-label={t("what plays")}>
      <div class="seq-head">
        <span class="seq-title">{t("what plays")}</span>
        <Segmented label={t("what plays, drawn as")} value={view} onChange={setView} options={VIEWS.map(([id, label]) => [id, tw(label)])} />
        <span class="grow"></span>
        <span class="seq-caption" aria-label={t("played: {order}", { order: order.map((f) => f + 1).join(" ") })}>
          {order.map((f, p) => <Fragment key={p}>{p ? " " : ""}<span class={(passes[p] ? "run" : "") + (p === now ? " now" : "")}>{f + 1}</span></Fragment>)}
          <span class="seq-sum"> · {t("{played} played · {ms} ms", { played: order.length, ms: total })}</span>
        </span>
      </div>
      {view === "timeline"
        ? <Timeline {...shared} durations={durations} starts={starts} total={total} onSeek={onSeek} />
        : <Pictures {...shared} />}
    </div>
  );
}

type TimelineProps = Shared & {
  durations: number[];
  starts: number[];
  total: number;
  onSeek: (position: number) => void;
};

// Runs labelled over their stretch of time: every pass of one run that follows the last.
function runLabels(parts: Stretch[]): { run: number; from: number; to: number }[] {
  const labels: { run: number; from: number; to: number }[] = [];
  for (const part of parts) {
    if (part.run === null) continue;
    const last = labels[labels.length - 1];
    if (last && last.run === part.run && last.to === part.from - 1) last.to = part.to;
    else labels.push({ run: part.run, from: part.from, to: part.to });
  }
  return labels;
}

type Peek = { p: number; x: number };

// Scrubbing the bar: a press seeks and holds, a move seeks while held and peeks while not, the
// arrows step one played position.
function useScrub({ order, starts, total, now, hit, onSeek }: TimelineProps) {
  const bar = useRef<HTMLDivElement | null>(null);
  const [isScrubbing, setScrubbing] = useState(false);
  const [peek, setPeek] = useState<Peek | null>(null);
  // The played position under the pointer, and where it is across the bar.
  const at = (event: PointerEvent): Peek => {
    const box = bar.current!.getBoundingClientRect(); // the pointer is on the bar
    const x = Math.min(Math.max(event.clientX - box.left, 0), box.width - 0.01);
    const ms = (x / Math.max(1, box.width)) * total;
    let p = 0;
    while (p + 1 < starts.length && starts[p + 1] <= ms) p++;
    return { p, x };
  };
  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    e.stopPropagation();
    onSeek(Math.min(Math.max(now + (e.key === "ArrowLeft" ? -1 : 1), 0), order.length - 1));
  };
  const onPointerDown = (e: PointerEvent) => {
    if (e.button !== 0) return;
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId); // the bar's own handler
    setScrubbing(true);
    setPeek(null);
    hit(at(e).p);
  };
  const onPointerMove = (e: PointerEvent) => {
    const where = at(e);
    if (isScrubbing) { if (where.p !== now) onSeek(where.p); return; }
    setPeek(where);
  };
  return { bar, peek, setPeek, setScrubbing, onKeyDown, onPointerDown, onPointerMove };
}

type SegmentProps = { part: Stretch; k: number; props: TimelineProps };

// One played position, as wide as its time: in a run or not, the run chosen, a pass's cut, picked, now.
function Segment({ part, k, props }: SegmentProps): JSX.Element {
  const { order, durations, runs, now, chosen, pickedFrames, held } = props;
  const p = part.from + k;
  const run = part.run !== null ? runs[part.run] : null;
  const isCut = k === 0 && (part.pass ?? 0) > 1;
  const isPicked = pickedFrames && !run && pickedFrames.has(order[p]);
  return (
    <span class={"seq-seg" + (run ? " run" : "") + (chosen(run) ? " on" : "") + (isCut ? " cut" : "")
        + (isPicked ? " picking" : "") + (held(p) ? " held" : "") + (p === now ? " now" : "")}
      style={`flex: ${durations[p]} 1 0`} title={`${p + 1}: ${t("frame {n}", { n: order[p] + 1 })} · ${durations[p]} ms`}>{order[p] + 1}</span>
  );
}

// Segments as wide as their time, the runs' labels over them, the playhead and the peek.
function Timeline(props: TimelineProps): JSX.Element {
  const { order, durations, starts, total, parts, runs, now, chosen, thumbOf } = props;
  const scrub = useScrub(props);
  const { peek } = scrub;
  const pct = (ms: number) => `${(ms / Math.max(1, total)) * 100}%`;
  return (
    <div class="seq-time">
      <div class="seq-labels" aria-hidden="true">
        {runLabels(parts).map((l) => (
          <span key={`${l.run}-${l.from}`} class={"seq-label" + (chosen(runs[l.run]) ? " on" : "")}
            style={`left: ${pct(starts[l.from])}; width: ${pct(starts[l.to] + durations[l.to] - starts[l.from])}`}>
            {runs[l.run] ? runLabel(runs[l.run]) : ""}</span>
        ))}
      </div>
      <div class="seq-bar" ref={scrub.bar} role="slider" tabindex={0} aria-label={t("where it plays")} aria-valuemin={1}
        aria-valuemax={order.length} aria-valuenow={now + 1} aria-valuetext={t("{at} of {count}, frame {n}", { at: now + 1, count: order.length, n: order[now] + 1 })}
        onKeyDown={scrub.onKeyDown} onPointerDown={scrub.onPointerDown} onPointerMove={scrub.onPointerMove}
        onPointerUp={() => scrub.setScrubbing(false)} onPointerLeave={() => scrub.setPeek(null)}>
        {parts.flatMap((part) => Array.from({ length: part.to - part.from + 1 }, (_, k) => <Segment key={part.from + k} part={part} k={k} props={props} />))}
        <span class="seq-head-px" style={`left: ${pct(starts[now])}`} aria-hidden="true"></span>
        {peek && (
          <span class="seq-peek" style={`left: ${peek.x}px`} aria-hidden="true">
            <Thumb src={thumbOf(order[peek.p])} lazy={false} />
            <span>{t("frame {n} · {ms} ms", { n: order[peek.p] + 1, ms: durations[peek.p] })}</span>
          </span>
        )}
      </div>
      <div class="seq-scale" aria-hidden="true"><span>0</span><span>{Math.round(total / 2)}</span><span>{total} ms</span></div>
    </div>
  );
}

// A small picture per played position ("8 · 5": the 8th played, frame 5), each pass of a run in
// a tinted group; the playing one outlined and scrolled to along the row.
function Pictures({ order, parts, runs, now, chosen, pickedFrames, hit, thumbOf, held }: Shared): JSX.Element {
  const row = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    const el = row.current;
    const tile = el && el.querySelector<HTMLElement>(".seq-pic.now");
    if (!el || !tile) return;
    const left = tile.offsetLeft - 8;
    const right = tile.offsetLeft + tile.offsetWidth + 8;
    if (left < el.scrollLeft) el.scrollLeft = left;
    else if (right > el.scrollLeft + el.clientWidth) el.scrollLeft = right - el.clientWidth;
  }, [now]);
  const pic = (p: number, inRun = false) => (
    <button type="button" key={p} class={"seq-pic" + (p === now ? " now" : "") + (held(p) ? " held" : "")
        + (pickedFrames && !inRun && pickedFrames.has(order[p]) ? " picking" : "")}
      title={t("{at}: frame {n}", { at: p + 1, n: order[p] + 1 })} aria-label={t("played {at}, frame {n}", { at: p + 1, n: order[p] + 1 })}
      aria-current={p === now ? "true" : undefined} onClick={() => hit(p)}>
      <Thumb draggable={false} src={thumbOf(order[p])} />
      <span class="mono">{p + 1} · {order[p] + 1}</span>
    </button>
  );
  return (
    <div class="seq-pics" ref={row}>
      {parts.map((part) => {
        const run = part.run !== null ? runs[part.run] : null;
        const positions = Array.from({ length: part.to - part.from + 1 }, (_, k) => part.from + k);
        if (!run) return positions.map((p) => pic(p));
        return (
          <div key={`g${part.from}`} class={"seq-group" + (chosen(run) ? " on" : "")} role="group"
            aria-label={`${runLabel(run)}, ${t("pass {n}", { n: part.pass })}`}>
            <span class="seq-group-label">{part.pass === 1 ? `${runLabel(run)} · ${t("pass {n}", { n: 1 })}` : t("pass {n}", { n: part.pass })}</span>
            <div class="seq-group-pics">{positions.map((p) => pic(p, true))}</div>
          </div>
        );
      })}
    </div>
  );
}
