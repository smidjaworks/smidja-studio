"use strict";

// The stage-level view of a running job: what is happening, per prompt and per
// image, rather than one number. PromptsJob shows the model's reply filling in;
// RenderJob shows every image from queued, through its sampler steps, to its
// thumbnail (or its error). Both read the job state state/progress.js polls.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { RenderLightbox } from "./lightbox.js";
import { clock } from "../state/progress.js";
import { MediaBadge } from "./pipeline_kind.js";
import * as api from "../lib/api.js";

// Shown when the server has stopped answering the progress poll, so a frozen bar
// is not mistaken for a slow render.
const LOST = "Lost contact with the workbench…";

// ---- shared ----------------------------------------------------------------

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
      <${Segments} states=${segs} label="Prompts received" now=${done.length} max=${total} />
      <span class="job-count"><b>${done.length}</b> / ${total} prompts</span>
    </div>
    <p class="hint">Prompts appear as the model writes them.</p>
  </div>
  <div class="plist jlist">
    ${rows.map((row, i) => row
      ? html`<div class=${"prow " + (row.status === "writing" ? "writing" : "")} key=${i}>
          <div class="pidx">${String(i + 1).padStart(2, "0")}</div>
          <div class="pbody">
            <div class="phead"><span class="plabel">${row.label || "…"}</span>
              ${row.status === "writing" && html`<span class="writing-tag">writing…</span>`}</div>
            <div class="ptext">${row.prompt}${row.status === "writing" && html`<span class="caret"></span>`}</div>
            ${row.axes?.length ? html`<div class="paxes">${row.axes.map((a) => html`<span class="chip">${a}</span>`)}</div>` : ""}
          </div>
          <span></span>
        </div>`
      : html`<div class="prow waiting" key=${i}>
          <div class="pidx">${String(i + 1).padStart(2, "0")}</div>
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
  return (elapsed / finished) * (items.length - finished);
}

function Tile({ item, prompt, skipping, onOpen }) {
  const cls = "rbox " + (item.status === "queued" && skipping ? "skip" : item.status);
  let body = html`<span class="rbox-note">${skipping && item.status === "queued" ? "skipped" : "queued"}</span>`;
  if (item.status === "done" && item.image_id)
    body = html`<img src=${api.generate.thumbUrl(item.image_id, 260)} alt=${prompt} /><${MediaBadge} item=${item} />`;
  else if (item.status === "running")
    body = html`<div class="rrun">
      <span class="rnode">${item.node || "starting"}</span>
      ${item.steps ? html`<div class="stepbar" role="progressbar" aria-label="Sampling steps"
          aria-valuemin="0" aria-valuemax=${item.steps} aria-valuenow=${item.step}>
          <span class="stripe" style=${`width: ${Math.round((100 * item.step) / item.steps)}%`}></span></div>
        <span class="rstep">step ${item.step} / ${item.steps}</span>`
        : html`<span class="rstep">waiting for ComfyUI</span>`}
    </div>`;
  else if (item.status === "failed")
    body = html`<div class="rfail"><b>Failed</b><span>${item.error}</span></div>`;
  const openable = item.status === "done" && item.image_id && onOpen;
  return html`<div class="rtile">
    ${openable
      ? html`<div class=${cls + " lbx-open"} role="button" tabindex="0" aria-label="enlarge image"
          onClick=${() => onOpen(item.image_id)}
          onKeyDown=${(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onOpen(item.image_id))}>${body}</div>`
      : html`<div class=${cls}>${body}</div>`}
    <div class="rcap">${item.status === "done" ? `seed ${item.seed}` : `image ${item.image_index + 1}`}</div>
  </div>`;
}

// What a render left behind, in the rows RenderJob drew while it ran: the
// spinner becomes a tick and there is no stop, so the page keeps its shape when
// the job ends. `images` are only this run's; the rest live in the gallery.
export function RenderResult({ images, prompts, failed, stopped, onOpen, onRetry }) {
  const bad = failed.length;
  const title = stopped
    ? `Stopped after ${images.length} ${images.length === 1 ? "image" : "images"}`
    : bad
    ? `Rendered ${images.length} of ${images.length + bad}: ${bad} failed`
    : `Rendered ${images.length} ${images.length === 1 ? "image" : "images"} from ${new Set(images.map((i) => i.prompt_index)).size} ${new Set(images.map((i) => i.prompt_index)).size === 1 ? "prompt" : "prompts"}`;
  const segs = [...images.map(() => "ok"), ...failed.map(() => "fail")];
  const indexes = [...new Set([...images.map((i) => i.prompt_index), ...failed.map((f) => f.prompt_index)])].sort((a, b) => a - b);
  return html`<div class=${"job" + (bad && !stopped ? " err" : "")}>
    <div class="job-head">
      <svg class=${"jtick" + (bad || stopped ? " warn" : "")} width="18" height="18" viewBox="0 0 24 24" fill="none"
        stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d=${bad || stopped ? "M12 7v6M12 17h.01" : "M20 6 9 17l-5-5"} /></svg>
      <span class="job-title">${title}</span>
      ${bad > 0 && !stopped && onRetry && html`<span class="grow"></span>
        <button class="btn filled" onClick=${() => onRetry(failed)}>${bad === 1
          ? "render the failed one again" : `render the ${bad} failed ones again`}</button>`}
    </div>
    <${Segments} states=${segs} label="Images rendered" now=${images.length} max=${segs.length} />
    ${(bad > 0 || stopped) && html`<p class="hint">The images that finished are kept below.</p>`}
  </div>
  <div class="rlist">
    ${indexes.map((pi) => {
      const mine = images.filter((i) => i.prompt_index === pi);
      // The list may have been edited since this run; only trust its label when
      // the prompt at that position is still the one the image was made from.
      const listed = prompts[pi];
      const p = listed && (!mine.length || listed.prompt === mine[0].prompt) ? listed : null;
      const lost = failed.filter((f) => f.prompt_index === pi);
      const total = mine.length + lost.length;
      return html`<div class="rprompt" key=${pi}>
        <div class="rhead">
          <span class="plabel"><span class="pidx">${String(pi + 1).padStart(2, "0")}</span> ${p ? p.label : "prompt " + (pi + 1)}</span>
          <span class=${"rchip " + (lost.length ? "fail" : "ok")}>${lost.length
            ? `${mine.length} / ${total}, ${lost.length} failed` : `${mine.length} / ${total} rendered`}</span>
        </div>
        <div class="rtext">${p ? p.prompt : mine[0]?.prompt}</div>
        <div class="rtiles">
          ${mine.map((img) => html`<div class="rtile" key=${img.id}>
            <div class="rbox done lbx-open" role="button" tabindex="0" aria-label="enlarge image"
              onClick=${() => onOpen(img.id)}
              onKeyDown=${(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onOpen(img.id))}>
              <img src=${api.generate.thumbUrl(img.id, 260)} alt=${img.prompt} /><${MediaBadge} item=${img} /></div>
            <div class="rcap">seed ${img.seed}</div>
          </div>`)}
          ${lost.map((f) => html`<div class="rtile" key=${"f" + f.index}>
            <div class="rbox failed"><div class="rfail"><b>Failed</b><span title=${f.error}>${f.error}</span>
              ${onRetry && html`<button class="btn tonal" aria-label=${`Retry image ${f.image_index + 1} of ${p ? p.label : "prompt " + (pi + 1)}`}
                onClick=${() => onRetry([f])}>retry</button>`}</div></div>
            <div class="rcap">image ${f.image_index + 1}</div>
          </div>`)}
        </div>
      </div>`;
    })}
  </div>`;
}

export function RenderJob({ job, prompts, onStop }) {
  const [openId, setOpenId] = useState(null);
  const items = job.items;
  const doneIds = items.filter((i) => i.status === "done" && i.image_id).map((i) => i.image_id);
  const finished = items.filter((i) => i.status === "done" || i.status === "failed").length;
  const failed = items.filter((i) => i.status === "failed").length;
  const rendered = items.filter((i) => i.status === "done").length;
  const running = items.find((i) => i.status === "running");
  const queued = items.filter((i) => i.status === "queued").length;
  const left = eta(items, job.elapsed_ms);
  const shown = running ? running.prompt_index + 1 : Math.min(finished + 1, prompts.length);
  // A retry covers only some prompts, so the others get no row.
  const byPrompt = prompts.map((p, pi) => ({ p, pi, tiles: items.filter((i) => i.prompt_index === pi) })).filter((r) => r.tiles.length);
  const state = { done: "ok", failed: "fail", running: "run", queued: "wait" };
  return html`<div class="job">
    <div class="job-head">
      <${Spinner} />
      <span class="job-title">${job.stalled ? LOST : job.cancelling ? "Stopping after this image…" : `Rendering ${items.length || job.total || ""} images`}</span>
      <span class="grow"></span>
      <button class="btn tonal" disabled=${job.cancelling} onClick=${onStop}>stop after this image</button>
    </div>
    <div class="job-stats">
      <div class="job-stat"><span>Image</span><b>${Math.min(finished + (running ? 1 : 0), items.length)} / ${items.length}</b></div>
      <div class="job-stat"><span>Prompt</span><b>${shown} / ${prompts.length}</b></div>
      <div class="job-stat"><span>Elapsed</span><b class="mono">${clock(job.elapsed_ms)}</b></div>
      <div class="job-stat"><span>Left, about</span><b class="mono">${left == null ? "…" : "~ " + clock(left)}</b></div>
    </div>
    <${Segments} states=${items.map((i) => state[i.status])} label="Images processed" now=${finished} max=${items.length} />
    <div class="legend">
      <span><i class="seg ok"></i>${rendered} rendered</span>
      ${failed > 0 && html`<span><i class="seg fail"></i>${failed} failed</span>`}
      ${running && html`<span><i class="seg run"></i>1 running</span>`}
      <span><i class="seg wait"></i>${queued} queued</span>
    </div>
  </div>
  <div class="rlist">
    ${byPrompt.map(({ p, pi, tiles }) => {
      const doneN = tiles.filter((t) => t.status === "done").length;
      const failN = tiles.filter((t) => t.status === "failed").length;
      const live = tiles.some((t) => t.status === "running");
      const label = failN ? `${doneN} / ${tiles.length}, ${failN} failed`
        : live ? "rendering" : doneN === tiles.length && tiles.length ? `${doneN} / ${tiles.length} rendered` : "queued";
      return html`<div class=${"rprompt" + (live ? " live" : "")} key=${pi}>
        <div class="rhead">
          <span class="plabel"><span class="pidx">${String(pi + 1).padStart(2, "0")}</span> ${p.label}</span>
          <span class=${"rchip " + (failN ? "fail" : live ? "run" : doneN ? "ok" : "")}>${label}</span>
        </div>
        <div class="rtext">${p.prompt}</div>
        <div class="rtiles">
          ${tiles.map((t) => html`<${Tile} key=${t.index} item=${t} prompt=${p.prompt} skipping=${job.cancelling} onOpen=${setOpenId} />`)}
        </div>
      </div>`;
    })}
  </div>
  ${openId && html`<${RenderLightbox} ids=${doneIds} id=${openId} onClose=${() => setOpenId(null)} />`}`;
}
