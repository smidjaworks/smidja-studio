"use strict";

// The frame set viewer: one set's frames at full size, in order, over the page, as the
// enlarge view is for a render. A filmstrip of every frame under the picture, a play button
// and its speed, and beside them what the drawer says of the set and the ways on. Frames come
// from the set's thumbnail route by index, so any known project's set can be shown, open or not.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { defineKeys, handle } from "../lib/keymap.js";

// The frame viewer's own keys, in the viewer scope: [ and ] step between sets.
defineKeys("viewer", {
  prevSet: { keys: ["["], label: "previous set" },
  nextSet: { keys: ["]"], label: "next set" },
});
import { bytesText, clamp } from "../lib/format.js";
import { NumberField } from "../ui/components.js";
import { IconArrowRight, IconChecklist, IconPause, IconPlay } from "../ui/icons.js";
import { EmptyState } from "../ui/empty.js";
import { History } from "./history.js";
import * as api from "../lib/api.js";
import { closeOnSelf, FrameStrip, StageNav, useViewerKeys, ViewerShell } from "./viewer_shell.js";
import { Facts } from "../ui/facts.js";

const BIG = 640;
const STRIP = 96;

// set: a frame sets place entry ({name, project, project_path, count, bytes, updated, external,
// used_by}), keyed by the caller so another set starts afresh. onOpen(set) opens it in pick; onRemove(set) asks to remove it (left out for a folder
// opened as it is); onStep(delta) moves to the previous or next set shown, when there is one.
export function FrameSetViewer({ set, onClose, onOpen, onRemove, onStep }) {
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [fps, setFps] = useState("12");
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
    const rate = clamp(Number(fps) || 12, 1, 60);
    const timer = setInterval(() => setIndex((at) => (at + 1) % count), 1000 / rate);
    return () => clearInterval(timer);
  }, [playing, fps, count]);

  const go = (at) => { setPlaying(false); setIndex(clamp(at, 0, count - 1)); };
  useViewerKeys({
    onClose,
    step: (by) => go(index + by),
    home: () => go(0),
    end: () => go(count - 1),
    toggle: () => setPlaying((p) => !p),
    keys: handle("viewer", {
      prevSet: () => (onStep ? onStep(-1) : false),
      nextSet: () => (onStep ? onStep(1) : false),
    }),
  });

  const main = html`<div class="fsv-main">
      <div class="lbx-stage" onClick=${closeOnSelf(onClose)}>
        <img class="lbx-img fsv-img" src=${url(index, BIG)} alt=${`${set.name}, frame ${index + 1}`} />
        <${StageNav} index=${index} last=${count - 1} onGo=${go} noun="frame" />
      </div>
      <div class="fsv-bar">
        <button type="button" class="btn tonal small" aria-label=${playing ? "pause" : "play"} title=${playing ? "pause (space)" : "play (space)"}
          onClick=${() => setPlaying((p) => !p)}>${playing ? html`<${IconPause} size="md" />` : html`<${IconPlay} size="md" />`}</button>
        <span class="mono hint fsv-at">frame ${index + 1} / ${count}</span>
        <span class="grow"></span>
        <div class="fsv-fps"><${NumberField} label="fps" value=${fps} min=${1} max=${60} step=${1} onInput=${(e) => setFps(e.currentTarget.value)} /></div>
      </div>
      <${FrameStrip} count=${count} index=${index} onPick=${go}
        cell=${(at) => html`<img loading="lazy" src=${url(at, STRIP)} alt="" />`} />
      <div class="fsv-hint">left / right step · space plays · ${onStep ? "[ ] previous / next set · " : ""}esc closes</div>
    </div>`;
  const foot = html`
    ${onRemove && html`<button class="btn text remove" onClick=${() => onRemove(set)}>remove…</button>`}
    <span class="grow"></span>
    <button class="btn filled" onClick=${() => onOpen(set)}>open in pick <${IconArrowRight} size="sm" /></button>`;
  return html`<${ViewerShell} className="fsv" label=${`${set.name}: frames`} main=${main} panelLabel="frame set details"
    title=${set.name} titleTip=${set.path} foot=${foot} onClose=${onClose}>
        <${Facts} className="fsv-facts" items=${[
          ["frames", set.count, { mono: true }],
          set.bytes != null && ["on disk", bytesText(set.bytes), { mono: true }],
          ["project", set.project + (set.external ? " · a folder opened as it is" : ""), { wide: true }],
        ]} />
        ${!set.external && html`<${History} kind="frameset" id=${set.name} project=${set.project_path}
          empty="Not made from another set, and nothing has been made from it yet." />`}
        <section class="lbx-block"><div class="lbx-label">used by</div>
          ${set.used_by.length === 0
            ? html`<${EmptyState} inline icon=${IconChecklist} title="nothing links to this set">A catalog slot that links it shows here.<//>`
            : html`<ul class="fs-used">${set.used_by.map((u) => html`<li key=${u}>${u}</li>`)}</ul>`}</section>
  <//>`;
}
