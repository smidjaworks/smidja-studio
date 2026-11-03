"use strict";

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

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { usePref } from "../../lib/prefs.js";
import { Segmented } from "../../ui/toggles.js";
import * as api from "./api.js";

const VIEWS = [["timeline", "timeline"], ["pictures", "pictures"]];
const runLabel = (run) => {
  const frames = run.from === run.to ? `${run.from + 1}` : `${run.from + 1} – ${run.to + 1}`;
  return run.times === 0 ? `${frames} until` : `${frames} ×${run.times}`;
};

// The played positions in stretches: one per pass of a run, and each position outside runs alone.
// A stretch is {run, pass, from, to} (positions, inclusive; run and pass null outside a run).
function stretches(passes, count) {
  const out = [];
  for (let p = 0; p < count; p++) {
    const where = passes && passes[p];
    const last = out[out.length - 1];
    if (where && last && last.run === where[0] && last.pass === where[1] && last.to === p - 1) last.to = p;
    else out.push({ run: where ? where[0] : null, pass: where ? where[1] : null, from: p, to: p });
  }
  return out;
}

/**
 * @param {{
 *   plan: {order: number[], effective: number[], passes?: (number[] | null)[]},
 *   runs: {from: number, to: number, times: number}[],
 *   selected: number | null,
 *   picking: {from: number, to: number} | null,
 *   base: number[],
 *   mode: string,
 *   position: number,
 *   onSeek: (position: number) => void,
 *   onChooseRun: (from: number) => void,
 *   v: string,
 * }} props
 */
export function PlayedSequence({ plan, runs, selected, picking, base, mode, position, onSeek, onChooseRun, v }) {
  const [view, setView] = usePref("animate.what_plays", "timeline", { valid: (x) => VIEWS.some(([id]) => id === x), scope: "global" });
  const order = plan.order;
  const durations = plan.effective;
  const passes = plan.passes || [];
  const now = Math.min(position, order.length - 1);
  const starts = [];
  let total = 0;
  for (const ms of durations) { starts.push(total); total += ms; }
  const runOf = (p) => (passes[p] ? runs[passes[p][0]] : null);
  const chosen = (run) => !!run && run.from === selected;
  // The frames being picked for a run on the strip (runs mode): dashed here too, until it is made.
  const pickedFrames = picking ? new Set(base.slice(base.indexOf(picking.from), base.indexOf(picking.to) + 1)) : null;
  // A click jumps there; on runs, one on a run also chooses it.
  const hit = (p) => {
    onSeek(p);
    const run = runOf(p);
    if (mode === "runs" && run) onChooseRun(run.from);
  };
  const parts = stretches(passes, order.length);

  return html`<div class="seq" role="group" aria-label="what plays">
    <div class="seq-head">
      <span class="seq-title">what plays</span>
      <${Segmented} label="what plays, drawn as" value=${view} onChange=${setView} options=${VIEWS} />
      <span class="grow"></span>
      <span class="seq-caption" aria-label=${`played: ${order.map((f) => f + 1).join(" ")}`}>
        ${order.map((f, p) => html`${p ? " " : ""}<span class=${(passes[p] ? "run" : "") + (p === now ? " now" : "")}>${f + 1}</span>`)}
        <span class="seq-sum"> · ${order.length} played · ${total} ms</span>
      </span>
    </div>
    ${view === "timeline"
      ? html`<${Timeline} order=${order} durations=${durations} starts=${starts} total=${total} passes=${passes}
          parts=${parts} runs=${runs} now=${now} chosen=${chosen} pickedFrames=${pickedFrames} hit=${hit} onSeek=${onSeek} v=${v} />`
      : html`<${Pictures} order=${order} parts=${parts} runs=${runs} now=${now} chosen=${chosen} pickedFrames=${pickedFrames} hit=${hit} v=${v} />`}
  </div>`;
}

// Segments as wide as their time, the runs' labels over them, the playhead and the peek.
function Timeline({ order, durations, starts, total, passes, parts, runs, now, chosen, pickedFrames, hit, onSeek, v }) {
  const bar = useRef(null);
  const [scrubbing, setScrubbing] = useState(false);
  const [peek, setPeek] = useState(/** @type {{p: number, x: number} | null} */ (null));
  const pct = (ms) => `${(ms / Math.max(1, total)) * 100}%`;
  // The played position under the pointer, and where it is across the bar.
  const at = (event) => {
    const box = bar.current.getBoundingClientRect();
    const x = Math.min(Math.max(event.clientX - box.left, 0), box.width - 0.01);
    const ms = (x / Math.max(1, box.width)) * total;
    let p = 0;
    while (p + 1 < starts.length && starts[p + 1] <= ms) p++;
    return { p, x };
  };
  // Runs labelled over their stretch of time: every pass of one run that follows the last.
  const labels = [];
  for (const part of parts) {
    if (part.run === null) continue;
    const last = labels[labels.length - 1];
    if (last && last.run === part.run && last.to === part.from - 1) last.to = part.to;
    else labels.push({ run: part.run, from: part.from, to: part.to });
  }
  return html`<div class="seq-time">
    <div class="seq-labels" aria-hidden="true">
      ${labels.map((l) => html`<span key=${`${l.run}-${l.from}`} class=${"seq-label" + (chosen(runs[l.run]) ? " on" : "")}
        style=${`left: ${pct(starts[l.from])}; width: ${pct(starts[l.to] + durations[l.to] - starts[l.from])}`}>
        ${runs[l.run] ? runLabel(runs[l.run]) : ""}</span>`)}
    </div>
    <div class="seq-bar" ref=${bar} role="slider" tabindex="0" aria-label="where it plays" aria-valuemin="1"
        aria-valuemax=${order.length} aria-valuenow=${now + 1} aria-valuetext=${`${now + 1} of ${order.length}, frame ${order[now] + 1}`}
        onKeyDown=${(e) => {
          if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
            e.preventDefault();
            e.stopPropagation();
            onSeek(Math.min(Math.max(now + (e.key === "ArrowLeft" ? -1 : 1), 0), order.length - 1));
          }
        }}
        onPointerDown=${(e) => {
          if (e.button !== 0) return;
          e.currentTarget.setPointerCapture(e.pointerId);
          setScrubbing(true);
          setPeek(null);
          hit(at(e).p);
        }}
        onPointerMove=${(e) => {
          const where = at(e);
          if (scrubbing) { if (where.p !== now) onSeek(where.p); return; }
          setPeek(where);
        }}
        onPointerUp=${() => setScrubbing(false)}
        onPointerLeave=${() => setPeek(null)}>
      ${parts.flatMap((part) => Array.from({ length: part.to - part.from + 1 }, (_, k) => {
        const p = part.from + k;
        const run = part.run !== null ? runs[part.run] : null;
        const cut = k === 0 && part.pass > 1;
        const picked = pickedFrames && !run && pickedFrames.has(order[p]);
        return html`<span key=${p} class=${"seq-seg" + (run ? " run" : "") + (chosen(run) ? " on" : "") + (cut ? " cut" : "")
            + (picked ? " picking" : "") + (p === now ? " now" : "")}
          style=${`flex: ${durations[p]} 1 0`} title=${`${p + 1}: frame ${order[p] + 1} · ${durations[p]} ms`}>${order[p] + 1}</span>`;
      }))}
      <span class="seq-head-px" style=${`left: ${pct(starts[now])}`} aria-hidden="true"></span>
      ${peek && html`<span class="seq-peek" style=${`left: ${peek.x}px`} aria-hidden="true">
        <img src=${api.animate.thumbUrl(order[peek.p], 96, v)} alt="" />
        <span>frame ${order[peek.p] + 1} · ${durations[peek.p]} ms</span></span>`}
    </div>
    <div class="seq-scale" aria-hidden="true"><span>0</span><span>${Math.round(total / 2)}</span><span>${total} ms</span></div>
  </div>`;
}

// A small picture per played position ("8 · 5": the 8th played, frame 5), each pass of a run in
// a tinted group; the playing one outlined and scrolled to along the row.
function Pictures({ order, parts, runs, now, chosen, pickedFrames, hit, v }) {
  const row = useRef(null);
  useEffect(() => {
    const el = row.current;
    const tile = el && el.querySelector(".seq-pic.now");
    if (!tile) return;
    const left = tile.offsetLeft - 8;
    const right = tile.offsetLeft + tile.offsetWidth + 8;
    if (left < el.scrollLeft) el.scrollLeft = left;
    else if (right > el.scrollLeft + el.clientWidth) el.scrollLeft = right - el.clientWidth;
  }, [now]);
  const pic = (p, inRun = false) => html`<button type="button" key=${p} class=${"seq-pic" + (p === now ? " now" : "")
      + (pickedFrames && !inRun && pickedFrames.has(order[p]) ? " picking" : "")}
    title=${`${p + 1}: frame ${order[p] + 1}`} aria-label=${`played ${p + 1}, frame ${order[p] + 1}`} aria-current=${p === now ? "true" : undefined}
    onClick=${() => hit(p)}>
    <img loading="lazy" draggable="false" alt="" src=${api.animate.thumbUrl(order[p], 96, v)} />
    <span class="mono">${p + 1} · ${order[p] + 1}</span>
  </button>`;
  return html`<div class="seq-pics" ref=${row}>
    ${parts.map((part) => {
      const run = part.run !== null ? runs[part.run] : null;
      const positions = Array.from({ length: part.to - part.from + 1 }, (_, k) => part.from + k);
      if (!run) return positions.map((p) => pic(p));
      return html`<div key=${`g${part.from}`} class=${"seq-group" + (chosen(run) ? " on" : "")} role="group"
          aria-label=${`${runLabel(run)}, pass ${part.pass}`}>
        <span class="seq-group-label">${part.pass === 1 ? `${runLabel(run)} · pass 1` : `pass ${part.pass}`}</span>
        <div class="seq-group-pics">${positions.map((p) => pic(p, true))}</div>
      </div>`;
    })}
  </div>`;
}
