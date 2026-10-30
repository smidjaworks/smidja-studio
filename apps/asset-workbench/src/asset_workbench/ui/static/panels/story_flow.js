"use strict";

// The flow of a dialog (story canvas 2026-10-29, 3E): the script's second view, read from its
// rows and never drawn by hand. A node is a block, the rows from a label (or the start) to the
// next label: its label, how many lines are said, its state changes, the first and last line, what
// it owes, and how it ends. An edge is a choice (one option, its words on the edge and its
// condition under them), a jump into another dialog (dashed, to a stub that opens it), or a block
// falling through to the next (grey, unlabelled). A choice or jump that names a label or dialog
// that is not there points at a red stub.
//
// The plane is the shared `usePlane` (shared/plane.js), as the map's: a dragged block keeps its
// place (saved on the row that starts it), *tidy* lays the blocks out again by their levels, *fit*
// shows everything. A click on a block lights it here and in the script (3F, beside); its card
// opens the script at the block. Beside the script (`beside`), the bar is left out.

import { useEffect, useMemo, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { t, tn, w } from "../lib/i18n.js";
import { defineKeys, useKeymap } from "../lib/keymap.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { EmptyState } from "../ui/empty.js";
import { IconQuote, IconX } from "../ui/icons.js";
import { OwedChip } from "../shared/owed.js";
import { curve, usePlane } from "../shared/plane.js";

const NODE_W = 240;
const NODE_H = 130;
const GAP_X = 90;
const GAP_Y = 60;
const PAD = 40;

export const GLYPH = { background: "▣", music: "♪", sound: "🔊" };

// The flow's keys (settings › keys).
defineKeys("story.flow", {
  close: { keys: ["escape"], label: w("close the card"), fixed: true },
});

// Where each node sits: its saved place, or its level (a column per step away from the start,
// walking the edges) and its row in that level; a node no edge reaches sits in a last column.
function layout(flow) {
  const level = new Map();
  const order = [];
  const out = new Map();
  flow.edges.forEach((e) => out.set(e.from, [...(out.get(e.from) || []), e.to]));
  const queue = flow.nodes.filter((n) => n.start).map((n) => n.id);
  queue.forEach((id) => level.set(id, 0));
  while (queue.length) {
    const id = queue.shift();
    order.push(id);
    for (const to of out.get(id) || []) {
      if (!level.has(to)) { level.set(to, level.get(id) + 1); queue.push(to); }
    }
  }
  const last = Math.max(-1, ...level.values()) + 1;
  flow.nodes.forEach((n) => { if (!level.has(n.id)) { level.set(n.id, last); order.push(n.id); } });
  const rows = new Map();
  const at = new Map();
  for (const id of order) {
    const l = level.get(id);
    const i = rows.get(l) || 0;
    rows.set(l, i + 1);
    at.set(id, { x: PAD + l * (NODE_W + GAP_X), y: PAD + i * (NODE_H + GAP_Y) });
  }
  flow.nodes.forEach((n) => {
    if (n.map_x != null || n.map_y != null) {
      const p = at.get(n.id);
      at.set(n.id, { x: n.map_x ?? p.x, y: n.map_y ?? p.y });
    }
  });
  return at;
}

export function DialogFlow({ data, picked, onPick, onOpenLine, onOpenDialog, onChanged, beside = false }) {
  const showBanner = useBanner();
  const flow = data.flow;
  const places = useMemo(() => layout(flow), [flow]);
  const ids = flow.nodes.map((n) => n.id);
  const byId = new Map(flow.nodes.map((n) => [n.id, n]));
  const [card, setCard] = useState(null);

  const { planeRef, planeProps, nodeDown, view, moving, at, fit } = usePlane({
    nodes: ids,
    placeOf: (id) => places.get(id),
    node: { w: NODE_W, h: NODE_H },
    pad: { x: PAD, y: PAD },
    onMoved: (id, x, y) => {
      const node = byId.get(id);
      if (!node || node.kind !== "block") return null;
      return api.story.lines.save({ id: node.line_id, map_x: x, map_y: y }).then(() => onChanged()).catch((e) => showBanner.error(e));
    },
    onPick: (id) => { setCard(id); onPick(id); },
    onClear: () => setCard(null),
  });
  useKeymap("story.flow", { close: () => setCard(null) }, { active: !!card });

  // Opened, the flow shows everything once (and again when its first block appears).
  const fitted = useRef(false);
  useEffect(() => { if (ids.length && !fitted.current) { fitted.current = true; fit(); } }, [ids.length > 0]);
  const placed = flow.nodes.filter((n) => n.kind === "block" && (n.map_x != null || n.map_y != null));
  const tidy = () => Promise.all(placed.map((n) => api.story.lines.save({ id: n.line_id, map_x: null, map_y: null })))
    .then(() => { onChanged(); showBanner.done(t("laid the flow out again")); }).catch((e) => showBanner.error(e));

  if (ids.length === 0) {
    return html`<${EmptyState} inline icon=${IconQuote} title=${t("nothing to draw yet")}>${t("Write a line in the script; the flow draws its blocks and the choices between them.")}<//>`;
  }
  const width = Math.max(...ids.map((id) => at(id).x + NODE_W)) + PAD * 2;
  const height = Math.max(...ids.map((id) => at(id).y + NODE_H)) + PAD * 2;
  const edgeOf = (e) => { const a = at(e.from); const b = at(e.to); return a && b ? curve(a, b, NODE_W, NODE_H) : null; };
  const chosen = card ? byId.get(card) : null;
  const chosenPlace = chosen ? at(chosen.id) : null;
  const key = (e, i) => `${e.from}>${e.to}#${i}`;

  return html`<div class=${"story-map story-flow" + (beside ? " beside" : "")} aria-label=${t("the flow")}>
    ${!beside && html`<div class="cat-row story-map-bar">
      <span class="hint">${t("a node is a run of lines; the words are edited in the script")}</span>
      <span class="grow"></span>
      <span class="story-legend"><i class="data"></i>${t("a choice")}</span>
      <span class="story-legend"><i class="next"></i>${t("on to the next")}</span>
      <span class="story-legend"><i class="jump"></i>${t("a jump to another dialog")}</span>
      <button type="button" class="btn tonal small" onClick=${tidy} disabled=${placed.length === 0}>${t("tidy")}</button>
      <button type="button" class="btn tonal small" onClick=${fit}>${t("fit")}</button>
    </div>`}
    <div class="story-plane" ref=${planeRef} ...${planeProps}>
      <div class="story-plane-in" style=${`transform:translate(${view.x}px, ${view.y}px) scale(${view.zoom});width:${width}px;height:${height}px`}>
        <svg class="story-edges" width=${width} height=${height} aria-hidden="true">
          <defs>
            <marker id="story-flow-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" /></marker>
          </defs>
          ${flow.edges.map((e, i) => { const c = edgeOf(e); return c && html`<path key=${key(e, i)} class=${"story-edge " + e.kind} d=${c.d} marker-end="url(#story-flow-arrow)" />`; })}
        </svg>
        ${flow.edges.map((e, i) => {
          if (e.kind === "next") return null;
          const c = edgeOf(e);
          return c && html`<span key=${"l" + key(e, i)} class=${"story-edge-label " + e.kind} style=${`left:${c.mx}px;top:${c.my}px`}>
            ${e.kind === "choice" ? `“${e.text}”` : `→ ${e.text}`}${e.condition && html`<i>${t("if {condition}", { condition: e.condition })}</i>`}</span>`;
        })}
        ${flow.nodes.map((n) => {
          const p = at(n.id);
          const lit = n.id === picked || n.id === card;
          const cls = "story-node " + n.kind + (lit ? " on" : "") + (n.start ? " start" : "") + (moving && moving.id === n.id ? " moving" : "");
          const style = `left:${p.x}px;top:${p.y}px;width:${NODE_W}px;min-height:${n.kind === "block" ? NODE_H : 0}px`;
          if (n.kind !== "block") {
            return html`<div key=${n.id} class=${cls} style=${style} role="button" tabIndex="0" onPointerDown=${(e) => nodeDown(e, n.id)}>
              <span class="story-node-title"><b class="mono">${n.kind === "jump" ? "→" : "?"}</b><b>${n.label}</b></span>
              ${n.kind === "jump"
                ? html`<span class="story-node-line"><span class="hint">${t("another dialog")}</span><span class="grow"></span><button type="button" class="btn text small" onClick=${(e) => { e.stopPropagation(); onOpenDialog(n.dialog_id); }}>${t("open")}</button></span>`
                : html`<span class="chip danger">${t("no label or dialog of that name")}</span>`}
            </div>`;
          }
          return html`<div key=${n.id} class=${cls} style=${style} role="button" tabIndex="0" aria-pressed=${lit}
            onPointerDown=${(e) => nodeDown(e, n.id)} onKeyDown=${(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setCard(card === n.id ? null : n.id); onPick(n.id); } }}>
            <span class="story-node-title"><b class="mono">${n.start ? t("start") : `== ${n.label}`}</b><span class="hint">${tn(n.lines, "{n} line", "{n} lines")}</span><span class="grow"></span><${OwedChip} count=${n.owed} /></span>
            ${n.states.length > 0 && html`<span class="story-node-line wrap">${n.states.map((s, i) => html`<span key=${i} class="chip">${GLYPH[s.what] || ""} ${s.text}</span>`)}</span>`}
            ${n.first && html`<span class="story-node-line said"><b>${n.first.speaker}</b> ${n.first.text}</span>`}
            ${n.lines > 2 && html`<span class="story-node-line hint">${tn(n.lines - 2, "… {n} more", "… {n} more")}</span>`}
            ${n.last && html`<span class="story-node-line said"><b>${n.last.speaker}</b> ${n.last.text}</span>`}
            ${(n.choices > 0 || n.foot.end) && html`<span class="story-node-foot">
              ${n.choices > 0 && html`<span class="chip info">${tn(n.choices, "{n} choice", "{n} choices")}</span>`}
              ${n.foot.end && html`<span class="hint">${t("ends")}${n.foot.gives.length ? ` · ${t("gives {flags}", { flags: n.foot.gives.join(", ") })}` : ""}</span>`}
            </span>`}
          </div>`;
        })}
        ${chosen && chosen.kind === "block" && chosenPlace && html`<div class="story-pop" style=${`left:${chosenPlace.x + NODE_W + 12}px;top:${chosenPlace.y}px`} role="dialog" aria-label=${chosen.start ? t("start") : chosen.label} onPointerDown=${(e) => e.stopPropagation()}>
          <div class="story-pop-head"><b>${chosen.start ? t("start") : chosen.label}</b><span class="mono hint">${tn(chosen.lines, "{n} line", "{n} lines")} · ${tn(chosen.owed, "{n} owed", "{n} owed")}</span><span class="grow"></span>
            <button type="button" class="icon-btn" title=${t("close")} aria-label=${t("close")} onClick=${() => setCard(null)}><${IconX} size="sm" /></button></div>
          <div class="cat-row">
            <button type="button" class="btn filled small" onClick=${() => { setCard(null); onOpenLine(chosen.line_id); }}>${t("open in the script")}</button>
          </div>
        </div>`}
      </div>
      ${!beside && html`<span class="story-plane-hint hint">${t("drag a block to place it (kept) · drag the plane to pan · the wheel zooms · click a block for its card")}</span>`}
    </div>
  </div>`;
}
