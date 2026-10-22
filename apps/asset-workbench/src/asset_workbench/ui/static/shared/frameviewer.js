"use strict";

// The frame set viewer: one set's frames at full size, in order, over the page, as the
// enlarge view is for a render. A filmstrip of every frame under the picture, a play button
// and its speed, and beside them what the drawer says of the set and the ways on. Frames come
// from the set's thumbnail route by index, so any known project's set can be shown, open or not.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { bytesText, plural } from "../lib/format.js";
import { useKeys } from "../lib/keys.js";
import { NumberField } from "../ui/components.js";
import { IconArrowRight, IconPause, IconPlay, IconX } from "../ui/icons.js";
import { History } from "./history.js";
import * as api from "../lib/api.js";

const BIG = 640;
const STRIP = 96;

function Chevron({ dir }) {
  return html`<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor"
    stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path d=${dir < 0 ? "M10 3 5 8l5 5" : "m6 3 5 5-5 5"} /></svg>`;
}

// set: a frame sets place entry ({name, project, project_path, count, bytes, updated, external,
// used_by}), keyed by the caller so another set starts afresh. onOpen(set) opens it in pick; onRemove(set) asks to remove it (left out for a folder
// opened as it is); onStep(delta) moves to the previous or next set shown, when there is one.
export function FrameSetViewer({ set, onClose, onOpen, onRemove, onStep }) {
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [fps, setFps] = useState("12");
  const strip = useRef(null);
  const count = Math.max(1, set.count || 0);
  const url = (at, w) => api.catalog.framesetThumbUrl(set.project_path, set.name, w, at);

  // Every frame is fetched once up front, so playing does not wait on each one.
  useEffect(() => {
    const held = [];
    for (let at = 0; at < count; at++) { const img = new Image(); img.src = url(at, BIG); held.push(img); }
    return () => held.forEach((img) => { img.src = ""; });
  }, [set.project_path, set.name, count]);
  useEffect(() => {
    if (!playing) return undefined;
    const rate = Math.min(60, Math.max(1, Number(fps) || 12));
    const timer = setInterval(() => setIndex((at) => (at + 1) % count), 1000 / rate);
    return () => clearInterval(timer);
  }, [playing, fps, count]);
  // The filmstrip follows the frame shown.
  useEffect(() => {
    const cell = strip.current && strip.current.children[index];
    if (cell) cell.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [index]);

  const go = (at) => { setPlaying(false); setIndex(Math.min(count - 1, Math.max(0, at))); };
  useKeys((event, key) => {
    if (key === "escape") { onClose(); return true; }
    if (event.ctrlKey || event.metaKey || event.altKey) return false;
    const target = event.target;
    if (key === "arrowleft") go(index - 1);
    else if (key === "arrowright") go(index + 1);
    else if (key === "home") go(0);
    else if (key === "end") go(count - 1);
    else if (key === " " && !(target && /^(BUTTON|A)$/.test(target.tagName))) { event.preventDefault(); setPlaying((p) => !p); }
    else if (onStep && key === "[") onStep(-1);
    else if (onStep && key === "]") onStep(1);
    else return false;
    return true;
  }, { modal: true, typing: "escape" });

  const closeOnScrim = (e) => { if (e.target === e.currentTarget) onClose(); };
  return html`<div class="lbx-scrim fsv" role="dialog" aria-modal="true" aria-label=${`${set.name}: frames`} onClick=${closeOnScrim}>
    <div class="fsv-main">
      <div class="lbx-stage" onClick=${closeOnScrim}>
        <button class="btn tonal small lbx-nav prev" aria-label="previous frame"
          disabled=${index === 0} onClick=${() => go(index - 1)}><${Chevron} dir=${-1} /></button>
        <img class="lbx-img fsv-img" src=${url(index, BIG)} alt=${`${set.name}, frame ${index + 1}`} />
        <button class="btn tonal small lbx-nav next" aria-label="next frame"
          disabled=${index === count - 1} onClick=${() => go(index + 1)}><${Chevron} dir=${1} /></button>
      </div>
      <div class="fsv-bar">
        <button type="button" class="btn tonal small" aria-label=${playing ? "pause" : "play"} title=${playing ? "pause (space)" : "play (space)"}
          onClick=${() => setPlaying((p) => !p)}>${playing ? html`<${IconPause} size=${14} />` : html`<${IconPlay} size=${14} />`}</button>
        <span class="mono hint fsv-at">frame ${index + 1} / ${count}</span>
        <span class="grow"></span>
        <div class="fsv-fps"><${NumberField} label="fps" value=${fps} min=${1} max=${60} step=${1} onInput=${(e) => setFps(e.currentTarget.value)} /></div>
      </div>
      <div class="fsv-strip" ref=${strip} role="listbox" aria-label="frames">
        ${Array.from({ length: count }, (_, at) => html`<button type="button" key=${at} role="option"
          aria-selected=${at === index} aria-label=${`frame ${at + 1}`}
          class=${"fsv-cell" + (at === index ? " on" : "")} onClick=${() => go(at)}>
          <img loading="lazy" src=${url(at, STRIP)} alt="" /></button>`)}
      </div>
      <div class="fsv-hint">left / right step · space plays · ${onStep ? "[ ] previous / next set · " : ""}esc closes</div>
    </div>
    <aside class="lbx-panel" aria-label="frame set details">
      <div class="lbx-head">
        <span class="lbx-title" title=${set.path}>${set.name}</span>
        <span class="grow"></span>
        <button class="icon-btn" aria-label="close" title="close (esc)" onClick=${onClose}><${IconX} size=${14} /></button>
      </div>
      <div class="lbx-body">
        <div class="fsv-facts">
          <span class="mono">${plural(set.count, "frame")}${set.bytes != null ? ` · ${bytesText(set.bytes)}` : ""}</span>
          <span class="hint">${set.project}${set.external ? " · a folder opened as it is" : ""}</span>
        </div>
        ${!set.external && html`<${History} kind="frameset" id=${set.name} project=${set.project_path}
          empty="Not made from another set, and nothing has been made from it yet." />`}
        <section class="lbx-block"><div class="lbx-label">used by</div>
          ${set.used_by.length === 0
            ? html`<div class="hint">No catalog entry links to this set.</div>`
            : html`<ul class="fs-used">${set.used_by.map((u) => html`<li key=${u}>${u}</li>`)}</ul>`}</section>
      </div>
      <div class="lbx-foot">
        ${onRemove && html`<button class="btn tonal" onClick=${() => onRemove(set)}>remove…</button>`}
        <span class="grow"></span>
        <button class="btn filled" onClick=${() => onOpen(set)}>open in pick <${IconArrowRight} size=${12} /></button>
      </div>
    </aside>
  </div>`;
}
