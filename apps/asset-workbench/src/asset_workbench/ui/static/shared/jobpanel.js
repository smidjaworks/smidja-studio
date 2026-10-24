"use strict";

// The stage-level view of a running job: what is happening, per prompt and per
// image, rather than one number. PromptsJob shows the model's reply filling in;
// RenderJob shows every image from queued, through its sampler steps, to its
// thumbnail (or its error), with the render line's controls: pause and resume, stop
// now or after this image, and pause, resume or stop one prompt. Both read the job
// state state/progress.js polls.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { RenderLightbox } from "./lightbox.js";
import { clock } from "../state/progress.js";
import { ImageTile } from "./imagetile.js";
import { MenuButton } from "../ui/components.js";
import { IconChevronDown, IconPause, IconPlay, IconStop, IconX } from "../ui/icons.js";
import * as api from "../lib/api.js";
import { pad } from "../lib/format.js";

// Shown when the server has stopped answering the progress poll, so a frozen bar
// is not mistaken for a slow render.
const LOST = "Lost contact with the workbench…";

// ---- shared ----------------------------------------------------------------

// How far a job has got, as a thin bar: filled to `done` of `total`, or sliding while the
// total is not known.
export function ProgressBar({ job }) {
  const known = job.total != null && job.total > 0;
  const percent = known ? Math.min(100, Math.round((100 * job.done) / job.total)) : 0;
  return html`<div class="progress-bar" role="progressbar" aria-label=${job.label}
      aria-valuemin="0" aria-valuemax="100" aria-valuenow=${known ? percent : null}>
    <span class=${known ? "" : "indeterminate"} style=${known ? `width: ${percent}%` : null}></span>
  </div>`;
}

// Under a clip prompt written from a picture, the prompt it was written from (its base).
function WrittenFrom({ p }) {
  const base = p && p.source && p.source.prompt;
  return base ? html`<div class="rtext-base" title=${base}>written from · <span aria-label="written from">${base}</span></div>` : null;
}

function Segments({ states, label, now, max }) {
  return html`<div class="segs" role="progressbar" aria-label=${label}
      aria-valuemin="0" aria-valuemax=${max} aria-valuenow=${now}
      style=${`grid-template-columns: repeat(${Math.max(states.length, 1)}, minmax(0, 1fr))`}>
    ${states.map((s, i) => html`<span class=${"seg " + s} key=${i}></span>`)}
  </div>`;
}

function Spinner() {
  return html`<svg class="jspin" width="18" height="18" viewBox="0 0 24 24" fill="none"
    stroke="currentColor" stroke-width="3" stroke-linecap="round" aria-hidden="true"><path d="M12 3a9 9 0 1 0 9 9" /></svg>`;
}

// ---- prompts ---------------------------------------------------------------

const PHASES = [
  ["connecting", "Connecting"],
  ["waiting", "Waiting for the model"],
  ["writing", "Writing"],
  ["parsing", "Parsing"],
];

export function PromptsJob({ job, count, onStop }) {
  const total = job.total || count;
  const at = Math.max(0, PHASES.findIndex(([id]) => id === job.phase));
  const done = job.items.filter((i) => i.status === "done");
  const writing = job.items.find((i) => i.status === "writing");
  const segs = Array.from({ length: total }, (_, i) =>
    i < done.length ? "ok" : i === done.length && writing ? "run" : "wait");
  const rows = Array.from({ length: Math.max(total, job.items.length) }, (_, i) => job.items[i] || null);
  return html`<div class="job">
    <div class="job-head">
      <${Spinner} />
      <span class="job-title">${job.stalled ? LOST : job.cancelling ? "Stopping…" : "Writing prompts"}</span>
      <span class="grow"></span>
      <span class="mono">${clock(job.elapsed_ms)}</span>
      <button class="btn tonal" disabled=${job.cancelling} onClick=${onStop}>stop</button>
    </div>
    <div class="phases">
      ${PHASES.map(([id, text], i) => html`<span key=${id}
        class=${"phase " + (i < at ? "done" : i === at && job.phase ? "live" : "wait")}>
        <span class="pdot"></span>${text}</span>`)}
    </div>
    <div class="job-line">
      <${Segments} states=${segs} label="prompts received" now=${done.length} max=${total} />
      <span class="job-count"><b>${done.length}</b> / ${total} prompts</span>
    </div>
    <p class="hint">Prompts appear as the model writes them.</p>
  </div>
  <div class="plist jlist">
    ${rows.map((row, i) => row
      ? html`<div class=${"prow " + (row.status === "writing" ? "writing" : "")} key=${i}>
          <div class="pidx">${pad(i + 1)}</div>
          <div class="pbody">
            <div class="phead"><span class="plabel">${row.label || "…"}</span>
              ${row.status === "writing" && html`<span class="writing-tag">writing…</span>`}</div>
            <div class="ptext">${row.prompt}${row.status === "writing" && html`<span class="caret"></span>`}</div>
            ${row.axes?.length ? html`<div class="paxes">${row.axes.map((a) => html`<span class="chip">${a}</span>`)}</div>` : ""}
          </div>
          <span></span>
        </div>`
      : html`<div class="prow waiting" key=${i}>
          <div class="pidx">${pad(i + 1)}</div>
          <div class="pbody"><span class="skel short"></span><span class="skel"></span></div>
          <span></span>
        </div>`)}
  </div>`;
}

// What a finished or interrupted prompt run says, for the banner above the rows.
export function PromptsOutcome({ incomplete, received, wanted, onKeep, onRetry }) {
  const stopped = incomplete.reason === "stopped";
  return html`<div class=${"job " + (stopped ? "" : "err")}>
    <div class="job-head">
      <span class="job-title">${stopped
        ? `Stopped after ${received} of ${wanted} prompts`
        : `Stopped after ${received} of ${wanted} prompts: the model's reply was cut off`}</span>
    </div>
    ${incomplete.error && html`<div class="job-error">${incomplete.error}</div>`}
    <p class="hint">The ${received} it already wrote are kept below.</p>
    <div class="job-actions">
      <button class="btn filled" onClick=${onRetry}>start over</button>
      <button class="btn tonal" onClick=${onKeep}>keep these ${received}</button>
    </div>
  </div>`;
}

// ---- rendering -------------------------------------------------------------

function eta(items, elapsed) {
  const finished = items.filter((i) => i.status === "done" || i.status === "failed").length;
  if (!finished) return null;
  const left = items.filter((i) => i.status === "queued" || i.status === "running").length;
  return (elapsed / finished) * left;
}

// A render in flight, as the tile a finished one becomes.
function Tile({ item, prompt, skipping, onOpen }) {
  const done = item.status === "done" && item.image_id;
  return html`<${ImageTile} compact status=${item.status} item=${item} skipping=${skipping}
    src=${done ? api.generate.thumbUrl(item.image_id, 260) : undefined} playSrc=${done ? api.generate.imageUrl(item.image_id) : undefined}
    alt=${prompt} error=${item.error}
    caption=${item.status === "done" ? `seed ${item.seed}` : `image ${item.image_index + 1}`}
    onOpen=${onOpen && (() => onOpen(item.image_id))} />`;
}

// What a render left behind, in the rows RenderJob drew while it ran: the
// spinner becomes a tick and there is no stop, so the page keeps its shape when
// the job ends. `images` are only this run's; the rest live in the gallery.
// `unfinished` are the images a stop left unmade (interrupted, or never sent), with
// their seeds; `onRetry` renders them as the run would have.
export function RenderResult({ images, prompts, failed, stopped, unfinished = [], onOpen, onRetry, onStar }) {
  const bad = failed.length;
  const cut = unfinished.filter((u) => u.aborted).length;
  const unmade = unfinished.length - cut;
  const wanted = images.length + bad + unfinished.length;
  const title = stopped
    ? `Stopped: ${images.length} of ${wanted} rendered`
    : bad
    ? `Rendered ${images.length} of ${images.length + bad}: ${bad} failed`
    : `Rendered ${images.length} ${images.length === 1 ? "image" : "images"} from ${new Set(images.map((i) => i.prompt_index)).size} ${new Set(images.map((i) => i.prompt_index)).size === 1 ? "prompt" : "prompts"}`;
  const segs = [...images.map(() => "ok"), ...failed.map(() => "fail"),
    ...unfinished.filter((u) => u.aborted).map(() => "abort"), ...unfinished.filter((u) => !u.aborted).map(() => "wait")];
  const indexes = [...new Set([...images.map((i) => i.prompt_index), ...failed.map((f) => f.prompt_index),
    ...unfinished.map((u) => u.prompt_index)])].sort((a, b) => a - b);
  return html`<div class=${"job" + (bad && !stopped ? " err" : stopped ? " stopped" : "")}>
    <div class="job-head">
      ${stopped
        ? html`<span class="jtick warn"><${IconStop} size=${18} /></span>`
        : html`<svg class=${"jtick" + (bad ? " warn" : "")} width="18" height="18" viewBox="0 0 24 24" fill="none"
            stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d=${bad ? "M12 7v6M12 17h.01" : "M20 6 9 17l-5-5"} /></svg>`}
      <span class="job-title">${title}</span>
      <span class="grow"></span>
      ${stopped && unfinished.length > 0 && onRetry && html`<button class="btn tonal small" onClick=${() => onRetry(unfinished)}>
        render the other ${unfinished.length}</button>`}
      ${bad > 0 && onRetry && html`<button class="btn filled" onClick=${() => onRetry(failed)}>${bad === 1
          ? "render the failed one again" : `render the ${bad} failed ones again`}</button>`}
    </div>
    <${Segments} states=${segs} label="images rendered" now=${images.length} max=${segs.length} />
    ${(stopped || cut > 0) && html`<div class="legend">
      <span><i class="seg ok"></i>${images.length} rendered</span>
      ${bad > 0 && html`<span><i class="seg fail"></i>${bad} failed</span>`}
      ${cut > 0 && html`<span><i class="seg abort"></i>${cut} interrupted</span>`}
      ${unmade > 0 && html`<span><i class="seg wait"></i>${unmade} not started</span>`}
    </div>`}
    ${(bad > 0 || stopped) && html`<p class="hint">The images that finished are kept below.${cut
      ? " An interrupted image is not a failure and leaves nothing behind." : ""}</p>`}
  </div>
  <div class="rlist">
    ${indexes.map((pi) => {
      const mine = images.filter((i) => i.prompt_index === pi);
      // The list may have been edited since this run; only trust its label when
      // the prompt at that position is still the one the image was made from.
      const listed = prompts[pi];
      const p = listed && (!mine.length || listed.prompt === mine[0].prompt) ? listed : null;
      const lost = failed.filter((f) => f.prompt_index === pi);
      const left = unfinished.filter((u) => u.prompt_index === pi);
      const total = mine.length + lost.length + left.length;
      const chip = lost.length ? `${mine.length} / ${total}, ${lost.length} failed`
        : left.length && !mine.length ? "not started"
        : left.length ? `${mine.length} / ${total}, stopped`
        : `${mine.length} / ${total} rendered`;
      return html`<div class=${"rprompt" + (left.length && !mine.length ? " dim" : "")} key=${pi}>
        <div class="rhead">
          <span class="plabel"><span class="pidx">${pad(pi + 1)}</span> ${p ? p.label : "prompt " + (pi + 1)}</span>
          <span class=${"rchip " + (lost.length ? "fail" : left.length ? "" : "ok")}>${chip}</span>
        </div>
        <div class="rtext-col"><div class="rtext">${p ? p.prompt : mine[0]?.prompt}</div><${WrittenFrom} p=${p} /></div>
        <div class="rtiles">
          ${mine.map((img) => html`<${ImageTile} compact key=${img.id} item=${img}
            src=${api.generate.thumbUrl(img.id, 260)} playSrc=${api.generate.imageUrl(img.id)} alt=${img.prompt} caption=${`seed ${img.seed}`}
            onOpen=${() => onOpen(img.id)} onStar=${onStar && (() => onStar(img))} />`)}
          ${lost.map((f) => html`<${ImageTile} compact key=${"f" + f.index} status="failed" error=${f.error}
            caption=${`image ${f.image_index + 1}`}
            retryLabel=${`Retry image ${f.image_index + 1} of ${p ? p.label : "prompt " + (pi + 1)}`}
            onRetry=${onRetry && (() => onRetry([f]))} />`)}
          ${left.map((u) => html`<${ImageTile} compact key=${"u" + u.image_index} status=${u.aborted ? "aborted" : "skipped"}
            caption=${`seed ${u.seed}`} />`)}
        </div>
      </div>`;
    })}
  </div>`;
}

// The ways a running render can be stopped, behind the stop button's caret.
const STOPS = (waiting) => [
  { id: "now", label: "Stop now", desc: "interrupts the image ComfyUI is on" },
  { id: "after", label: "Stop after this image", desc: "lets it finish, sends no more" },
  ...(waiting > 0 ? ["divider", { id: "all", label: "Stop and clear waiting renders",
    desc: `also drops the ${waiting === 1 ? "render" : waiting + " renders"} queued behind this one` }] : []),
];

// `controls` are the render line's (useJob's `renders`); without them the panel only shows.
export function RenderJob({ job, prompts, onStop, controls, waiting = 0 }) {
  const [openId, setOpenId] = useState(null);
  const items = job.items;
  const held = job.held || [];
  const stoppedPrompts = job.stopped_prompts || [];
  // A queued image of a held prompt waits for it to be let go.
  const statusOf = (i) => (i.status === "queued" && held.includes(i.prompt_index) ? "held" : i.status);
  const doneIds = items.filter((i) => i.status === "done" && i.image_id).map((i) => i.image_id);
  const finished = items.filter((i) => ["done", "failed", "aborted", "skipped"].includes(i.status)).length;
  const failed = items.filter((i) => i.status === "failed").length;
  const rendered = items.filter((i) => i.status === "done").length;
  const cut = items.filter((i) => i.status === "aborted").length;
  const running = items.find((i) => i.status === "running");
  const heldN = items.filter((i) => statusOf(i) === "held").length;
  const queued = items.filter((i) => statusOf(i) === "queued").length;
  const left = eta(items, job.elapsed_ms);
  const shown = running ? running.prompt_index + 1 : Math.min(finished + 1, prompts.length);
  const paused = !!job.paused;
  // Paused while ComfyUI is still on an image: it holds once that one is done.
  const pausing = paused && !!running;
  // A retry covers only some prompts, so the others get no row.
  const byPrompt = prompts.map((p, pi) => ({ p, pi, tiles: items.filter((i) => i.prompt_index === pi) })).filter((r) => r.tiles.length);
  const state = { done: "ok", failed: "fail", running: "run", queued: "wait", held: "hold", aborted: "abort", skipped: "skip" };
  const title = job.stalled ? LOST
    : job.aborting ? "Stopping now…"
    : job.cancelling ? "Stopping after this image…"
    : pausing ? `Pausing after this image: ${rendered} of ${items.length} rendered`
    : paused ? `Paused: ${rendered} of ${items.length} rendered`
    : `Rendering ${items.length || job.total || ""} images`;
  const stop = (how) => {
    if (how === "after") onStop();
    else if (how === "all") controls.stopAll(true);
    else controls.abort(job.id);
  };
  return html`<div class=${"job" + (paused ? " paused" : "")}>
    <div class="job-head">
      ${paused ? html`<span class="jspin still"><${IconPause} size=${16} /></span>` : html`<${Spinner} />`}
      <span class="job-title">${title}</span>
      ${paused && !pausing && html`<span class="rchip hold">paused</span>`}
      <span class="grow"></span>
      ${controls && html`
        ${paused
          ? html`<button type="button" class="btn tonal small" onClick=${controls.resume}><${IconPlay} size=${14} /> resume</button>`
          : html`<button type="button" class="btn tonal small" disabled=${job.cancelling}
              title="hold once the image ComfyUI is on is done" onClick=${controls.pause}><${IconPause} size=${14} /> pause</button>`}
        <span class="split">
          <button type="button" class="btn tonal small stopper" disabled=${job.cancelling}
            title="stop now: the image ComfyUI is on is interrupted" onClick=${() => stop("now")}><${IconStop} size=${14} /> stop</button>
          <${MenuButton} label="more ways to stop" icon=${html`<${IconChevronDown} size=${14} />`} disabled=${job.cancelling}
            items=${STOPS(waiting)} onPick=${stop} />
        </span>`}
      ${!controls && onStop && html`<button class="btn tonal" disabled=${job.cancelling} onClick=${onStop}>stop after this image</button>`}
    </div>
    <div class="job-stats">
      <div class="job-stat"><span>Image</span><b>${Math.min(finished + (running ? 1 : 0), items.length)} / ${items.length}</b></div>
      <div class="job-stat"><span>Prompt</span><b>${shown} / ${prompts.length}</b></div>
      <div class="job-stat"><span>Elapsed</span><b class="mono">${clock(job.elapsed_ms)}${paused && !pausing ? " · stopped" : ""}</b></div>
      <div class="job-stat"><span>Left, about</span><b class="mono">${left == null ? "…" : "~ " + clock(left)}</b></div>
    </div>
    <${Segments} states=${items.map((i) => state[statusOf(i)])} label="images processed" now=${finished} max=${items.length} />
    <div class="legend">
      <span><i class="seg ok"></i>${rendered} rendered</span>
      ${failed > 0 && html`<span><i class="seg fail"></i>${failed} failed</span>`}
      ${cut > 0 && html`<span><i class="seg abort"></i>${cut} interrupted</span>`}
      ${running && html`<span><i class="seg run"></i>1 running</span>`}
      ${heldN > 0 && html`<span><i class="seg hold"></i>${heldN} held</span>`}
      <span><i class="seg wait"></i>${queued} queued</span>
    </div>
    ${paused && html`<p class="hint">${pausing
      ? "The image ComfyUI is on finishes first; then the render holds."
      : "Nothing is lost: resume carries on with the next image, with the same seeds."}</p>`}
  </div>
  <div class="rlist">
    ${byPrompt.map(({ p, pi, tiles }) => {
      const doneN = tiles.filter((t) => t.status === "done").length;
      const failN = tiles.filter((t) => t.status === "failed").length;
      const live = tiles.some((t) => t.status === "running");
      const isHeld = held.includes(pi);
      const isStopped = stoppedPrompts.includes(pi);
      const open = tiles.some((t) => t.status === "queued" || t.status === "running");
      const label = isStopped ? `${doneN} / ${tiles.length}, stopped`
        : failN ? `${doneN} / ${tiles.length}, ${failN} failed`
        : isHeld ? "held"
        : live ? "rendering" : doneN === tiles.length && tiles.length ? `${doneN} / ${tiles.length} rendered`
        : doneN ? `${doneN} / ${tiles.length}` : "waiting";
      const which = `prompt ${pi + 1}`;
      return html`<div class=${"rprompt" + (live ? " live" : "") + (isHeld ? " held" : "")} key=${pi}>
        <div class="rhead">
          <span class="plabel"><span class="pidx">${pad(pi + 1)}</span> ${p.label}</span>
          <div class="rrow">
            <span class=${"rchip " + (failN ? "fail" : isHeld ? "hold" : live ? "run" : doneN && !isStopped ? "ok" : "")}>${label}</span>
            ${controls && open && !isStopped && !job.cancelling && html`
              ${isHeld
                ? html`<button type="button" class="icon-btn on" title="resume this prompt" aria-label=${"resume " + which}
                    onClick=${() => controls.prompt(job.id, pi, "release")}><${IconPlay} size=${12} /></button>`
                : html`<button type="button" class="icon-btn" title="pause this prompt; the others go on" aria-label=${"pause " + which}
                    onClick=${() => controls.prompt(job.id, pi, "hold")}><${IconPause} size=${12} /></button>`}
              <button type="button" class="icon-btn danger" title="stop this prompt" aria-label=${"stop " + which}
                onClick=${() => controls.prompt(job.id, pi, "stop")}><${IconStop} size=${12} /></button>`}
          </div>
        </div>
        <div class="rtext-col"><div class="rtext">${p.prompt}</div><${WrittenFrom} p=${p} /></div>
        <div class="rtiles">
          ${tiles.map((t) => html`<${Tile} key=${t.index} item=${{ ...t, status: statusOf(t) }} prompt=${p.prompt}
            skipping=${job.cancelling || isStopped} onOpen=${setOpenId} />`)}
        </div>
      </div>`;
    })}
  </div>
  ${openId && html`<${RenderLightbox} ids=${doneIds} id=${openId} onClose=${() => setOpenId(null)} />`}`;
}

// The renders waiting behind the running one, each with its way off the line.
export function WaitingRenders({ queued, onCancel }) {
  if (!queued.length) return null;
  return html`<div class="job waiting-list">
    <div class="job-head">
      <span class="wl-title">Waiting</span>
      <span class="hint">${queued.length} ${queued.length === 1 ? "render" : "renders"} · each starts when the one before ends</span>
      <span class="grow"></span>
      <button class="btn tonal small" onClick=${() => queued.forEach((q) => onCancel(q.id))}>cancel all waiting</button>
    </div>
    <ol class="wlist">
      ${queued.map((q, n) => html`<li class="wrow" key=${q.id}>
        <span class="mono">${n + 1}</span>
        <span class="wlabel">${waitingLabel(q)}</span>
        <span class="hint">${q.entry && q.entry.asked_at ? "asked " + q.entry.asked_at.slice(11, 16) : ""}</span>
        <button type="button" class="icon-btn" aria-label=${"take render " + (n + 1) + " off the line"}
          disabled=${q.cancelling} onClick=${() => onCancel(q.id)}><${IconX} size=${12} /></button>
      </li>`)}
    </ol>
  </div>`;
}

// What a waiting render is, in a few words, from what it was asked with.
function waitingLabel(job) {
  const e = job.entry;
  if (!e) return job.label;
  const b = e.body || {};
  if (e.kind === "queue") return `Render every prompt × ${b.images_per_prompt || 1}`;
  if (e.kind === "retry") return `Render ${(b.items || []).length} failed ${(b.items || []).length === 1 ? "image" : "images"} again`;
  if (e.kind === "more") return `More like this × ${b.count || 8}`;
  if (e.kind === "prompts") return e.label && e.label.startsWith("refine")
    ? e.label : `Render prompt ${(b.indices || []).map((i) => pad(i + 1)).join(", ")} × ${b.count || 1}`;
  if (e.kind === "items") return `The rest of an interrupted render · ${(b.items || []).length} images`;
  return job.label;
}
