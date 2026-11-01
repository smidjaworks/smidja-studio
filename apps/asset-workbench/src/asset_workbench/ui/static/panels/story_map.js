"use strict";

// The map view of the story place (story canvas 2026-10-29, 1E): a lane per act, a node per quest,
// and how the quests hang together. A solid edge is read from the data, never drawn: a quest that
// gives a flag points at every quest that needs it, the flag's name on the edge. A dashed edge is a
// tie drawn by hand ("relates"), for what the flags do not say. A quest that needs a flag nobody
// gives is outlined in red.
//
// Nodes are laid out along their lane in the outline's order; a node dragged somewhere keeps that
// place (saved on the quest), *tidy* lays the lanes out again. The plane itself (pan, zoom, drag,
// fit) is the shared `usePlane` (shared/plane.js), the same one a dialog's flow stands on. A click
// on a node opens its card: what it needs and from whom, what it gives and to whom, *open the
// quest*, *relate to…* (then click the other quest), and its hand ties with a way to take one off.

import { useEffect, useMemo, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { t, tn, w } from "../lib/i18n.js";
import { defineKeys, useKeymap } from "../lib/keymap.js";
import { useAnswer } from "../lib/hooks.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { Chip } from "../ui/chip.js";
import { EmptyState, Loading } from "../ui/empty.js";
import { IconStory, IconX } from "../ui/icons.js";
import { StepPips } from "../shared/catalog_status.js";
import { OwedChip } from "../shared/owed.js";
import { curve, usePlane } from "../shared/plane.js";
import { indexById } from "../lib/collections.js";

const NODE_W = 230;
const NODE_H = 88;
const LANE_H = 180;
const LANE_PAD = 48;
const GAP_X = 60;

const KIND_WORDS = { main: () => t("main"), side: () => t("side"), barks: () => t("barks") };

// The map's keys (settings › keys).
defineKeys("story.map", {
  close: { keys: ["escape"], label: w("close the card"), fixed: true },
});

// Where each node sits: its saved place, or its slot along its lane.
function layout(data) {
  const at = new Map();
  data.lanes.forEach((lane, row) => {
    lane.quests.forEach((q, i) => {
      at.set(q.id, {
        x: q.map_x ?? GAP_X + i * (NODE_W + GAP_X),
        y: q.map_y ?? row * LANE_H + LANE_PAD,
      });
    });
  });
  return at;
}

export function StoryMap({ version, current, onOpen, onChanged }) {
  const showBanner = useBanner();
  const [data] = useAnswer(() => api.story.map(), [version], { onError: (e) => showBanner.error(e) });
  const [picked, setPicked] = useState(current);
  const [relating, setRelating] = useState(false);
  const state = useRef({});
  state.current = { picked, relating };

  const places = useMemo(() => (data ? layout(data) : new Map()), [data]);
  const nodes = data ? data.lanes.flatMap((l) => l.quests) : [];
  const byId = indexById(nodes);
  const lonely = new Map();
  (data ? data.lonely : []).forEach((l) => lonely.set(l.quest_id, [...(lonely.get(l.quest_id) || []), l.flag]));

  const { planeRef, planeProps, nodeDown, view, moving, at, fit } = usePlane({
    nodes: nodes.map((q) => q.id),
    placeOf: (id) => places.get(id),
    node: { w: NODE_W, h: NODE_H },
    pad: { x: GAP_X, y: LANE_PAD },
    ready: data !== null,
    onMoved: (id, x, y) => api.story.quests.save({ id, map_x: x, map_y: y }).then(() => onChanged()).catch((e) => showBanner.error(e)),
    onPick: (id) => {
      const { picked: was, relating: tying } = state.current;
      if (tying && was && was !== id) {
        api.story.relations.save({ from_id: was, to_id: id, label: t("relates") })
          .then(() => { setRelating(false); onChanged(); }).catch((e) => showBanner.error(e));
        return;
      }
      setRelating(false);
      setPicked(id);
    },
    onClear: () => { setPicked(null); setRelating(false); },
  });

  useKeymap("story.map", { close: () => { setRelating(false); setPicked(null); } }, { active: !!(relating || picked) });

  // Opened, the map shows everything once; after that the view is the person's.
  const fitted = useRef(false);
  useEffect(() => { if (data && !fitted.current) { fitted.current = true; fit(); } }, [data]);
  const tidy = () => Promise.all(nodes.filter((q) => q.map_x != null || q.map_y != null)
    .map((q) => api.story.quests.save({ id: q.id, map_x: null, map_y: null })))
    .then(() => { onChanged(); showBanner.done(t("laid the lanes out again")); }).catch((e) => showBanner.error(e));
  const unrelate = (id) => api.story.relations.remove(id).then(() => onChanged()).catch((e) => showBanner.error(e));

  if (data === null) return html`<${Loading}>${t("reading the map…")}<//>`;
  if (nodes.length === 0) {
    return html`<${EmptyState} icon=${IconStory} title=${t("nothing to map yet")}>${t("Make a quest in the outline; once its steps need and give flags, the map draws the edges between the quests.")}<//>`;
  }
  const chosen = picked ? byId.get(picked) : null;
  const width = Math.max(...nodes.map((q) => at(q.id).x + NODE_W)) + GAP_X * 2;
  const laneRows = data.lanes.map((lane, row) => ({ lane, top: row * LANE_H, bottom: (row + 1) * LANE_H }));
  const height = Math.max(laneRows.length * LANE_H, ...nodes.map((q) => at(q.id).y + NODE_H + LANE_PAD));
  const edgeOf = (fromId, toId) => { const a = at(fromId); const b = at(toId); return a && b ? curve(a, b, NODE_W, NODE_H) : null; };
  const ties = chosen ? data.relations.filter((r) => r.from_id === chosen.id || r.to_id === chosen.id) : [];
  const chosenPlace = chosen ? at(chosen.id) : null;

  return html`<div class="story-map" aria-label=${t("the map")}>
    <div class="cat-row story-map-bar">
      <span class="hint">${t("an arrow is a flag one quest gives and another needs; a dashed line is a tie drawn by hand")}</span>
      <span class="grow"></span>
      <span class="story-legend"><i class="data"></i>${t("gives → needs")}</span>
      <span class="story-legend"><i class="hand"></i>${t("relates (by hand)")}</span>
      <button type="button" class="btn tonal small" onClick=${tidy} disabled=${!nodes.some((q) => q.map_x != null || q.map_y != null)}>${t("tidy")}</button>
      <button type="button" class="btn tonal small" onClick=${fit}>${t("fit")}</button>
    </div>
    <div class=${"story-plane" + (relating ? " relating" : "")} ref=${planeRef} ...${planeProps}>
      <div class="story-plane-in" style=${`transform:translate(${view.x}px, ${view.y}px) scale(${view.zoom});width:${width}px;height:${height}px`}>
        ${laneRows.map(({ lane, top }, i) => html`<div key=${lane.act.id} class="story-lane" style=${`top:${top}px;height:${LANE_H}px;width:${width}px`}>
          <span class="story-lane-title"><span class="micro">${t("act {n}", { n: i + 1 })}</span><b>${lane.act.name}</b>
            <${OwedChip} count=${lane.quests.reduce((n, q) => n + q.owed, 0)} /></span>
        </div>`)}
        <svg class="story-edges" width=${width} height=${height} aria-hidden="true">
          <defs>
            <marker id="story-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" /></marker>
          </defs>
          ${data.relations.map((r) => { const c = edgeOf(r.from_id, r.to_id); return c && html`<path key=${r.id} class="story-edge hand" d=${c.d} />`; })}
          ${data.edges.map((e) => { const c = edgeOf(e.from, e.to); return c && html`<path key=${e.from + e.to + e.flag} class="story-edge" d=${c.d} marker-end="url(#story-arrow)" />`; })}
        </svg>
        ${data.edges.map((e) => { const c = edgeOf(e.from, e.to); return c && html`<span key=${"l" + e.from + e.to + e.flag} class="story-edge-label" style=${`left:${c.mx}px;top:${c.my}px`}>${e.flag}</span>`; })}
        ${data.relations.map((r) => { const c = edgeOf(r.from_id, r.to_id); return c && html`<span key=${"r" + r.id} class="story-edge-label hand" style=${`left:${c.mx}px;top:${c.my}px`}>${r.label || t("relates")}</span>`; })}
        ${nodes.map((q) => {
          const p = at(q.id);
          const missing = lonely.get(q.id);
          return html`<div key=${q.id} class=${"story-node" + (q.id === picked ? " on" : "") + (q.kind === "barks" ? " barks" : "") + (missing ? " lonely" : "") + (moving && moving.id === q.id ? " moving" : "")}
            style=${`left:${p.x}px;top:${p.y}px;width:${NODE_W}px;min-height:${NODE_H}px`} role="button" tabIndex="0" aria-pressed=${q.id === picked}
            onPointerDown=${(e) => nodeDown(e, q.id)} onKeyDown=${(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setPicked(picked === q.id ? null : q.id); } }}>
            <span class="story-node-title"><b>${q.name}</b><span class="chip">${KIND_WORDS[q.kind] ? KIND_WORDS[q.kind]() : q.kind}</span></span>
            <span class="story-node-line"><${StepPips} states=${q.states} label=${tn(q.steps, "{n} step", "{n} steps")} /><span class="hint">${tn(q.steps, "{n} step", "{n} steps")}</span><span class="grow"></span><${OwedChip} count=${q.owed} /></span>
            ${(q.gives.length > 0 || missing) && html`<span class="story-node-line wrap">
              ${q.gives.map((f) => html`<span key=${f} class="chip info">${t("gives {flag}", { flag: f })}</span>`)}
              ${missing && html`<span class="chip danger">${t("needs a flag nobody gives: {flags}", { flags: missing.join(", ") })}</span>`}
            </span>`}
          </div>`;
        })}
        ${chosen && chosenPlace && html`<div class="story-pop" style=${`left:${chosenPlace.x + NODE_W + 12}px;top:${chosenPlace.y}px`} role="dialog" aria-label=${chosen.name} onPointerDown=${(e) => e.stopPropagation()}>
          <div class="story-pop-head"><b>${chosen.name}</b><span class="grow"></span>
            <button type="button" class="icon-btn" title=${t("close")} aria-label=${t("close")} onClick=${() => { setPicked(null); setRelating(false); }}><${IconX} size="sm" /></button></div>
          ${chosen.needs.length > 0 && html`<div class="story-pop-line"><span class="micro">${t("needs")}</span>${chosen.needs.map((f) => {
            const from = data.edges.filter((e) => e.to === chosen.id && e.flag === f).map((e) => byId.get(e.from)?.name).filter(Boolean);
            const own = chosen.gives.includes(f);
            return html`<span key=${f} class="hint">${f}${from.length ? ` ← ${from.join(", ")}` : ` · ${own ? t("given earlier in this quest") : t("nobody gives it")}`}</span>`;
          })}</div>`}
          ${chosen.gives.length > 0 && html`<div class="story-pop-line"><span class="micro">${t("gives")}</span>${chosen.gives.map((f) => {
            const to = data.edges.filter((e) => e.from === chosen.id && e.flag === f).map((e) => byId.get(e.to)?.name).filter(Boolean);
            return html`<span key=${f} class="hint">${f}${to.length ? ` → ${to.join(", ")}` : ""}</span>`;
          })}</div>`}
          ${ties.length > 0 && html`<div class="story-pop-line"><span class="micro">${t("ties")}</span>${ties.map((r) => {
            const other = byId.get(r.from_id === chosen.id ? r.to_id : r.from_id);
            return html`<${Chip} key=${r.id} label=${other ? other.name : r.id} removeLabel=${t("take the tie to {name} off", { name: other ? other.name : "" })} onRemove=${() => unrelate(r.id)}>${other ? other.name : "?"}<//>`;
          })}</div>`}
          <div class="cat-row">
            <button type="button" class="btn filled small" onClick=${() => onOpen(chosen.id)}>${t("open the quest")}</button>
            <button type="button" class=${relating ? "btn filled small" : "btn tonal small"} aria-pressed=${relating} onClick=${() => setRelating(!relating)}>${relating ? t("click the other quest…") : t("relate to…")}</button>
          </div>
        </div>`}
      </div>
      <span class="story-plane-hint hint">${t("drag a node to place it (kept) · drag the plane to pan · the wheel zooms · click a node for its card")}</span>
    </div>
  </div>`;
}
