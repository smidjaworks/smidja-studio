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
// opens the script at the block. Beside the script (`beside`), the bar is left out. Where the
// nodes sit is flow_model.ts; the nodes, edges and card are flow_parts.tsx.

import type { JSX } from "preact";
import { useEffect, useMemo, useRef, useState } from "../../vendor/hooks.module.js";
import { t, w } from "../../lib/i18n.js";
import { defineKeys, useKeymap } from "../../lib/keymap.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { EmptyState } from "../../ui/empty.js";
import { IconQuote } from "../../ui/icons.js";
import { usePlane } from "../../shared/plane.js";
import type { Place } from "../../shared/plane.js";
import { NODE_H, NODE_W, PAD, layout } from "./flow_model.js";
import { BlockCard, FlowEdges, FlowNodeView } from "./flow_parts.js";
import type { DialogView, FlowNode } from "./model.js";

export { GLYPH } from "./flow_model.js";

// The flow's keys (settings › keys).
defineKeys("story.flow", {
  close: { keys: ["escape"], label: w("close the card"), fixed: true },
});

export type DialogFlowProps = {
  data: DialogView;
  picked: string | null;
  onPick: (nodeId: string) => void;
  onOpenLine: (lineId: string) => void;
  onOpenDialog: (id: string) => void;
  onChanged: () => void;
  beside?: boolean;
};

// The plane the blocks sit on, the block whose card is open, and *tidy*.
function useFlow({ data, onPick, onChanged }: DialogFlowProps) {
  const showBanner = useBanner();
  const flow = data.flow;
  const places = useMemo(() => layout(flow), [flow]);
  const ids = flow.nodes.map((node) => node.id);
  const byId = new Map(flow.nodes.map((node) => [node.id, node]));
  const [card, setCard] = useState<string | null>(null);
  const plane = usePlane({
    nodes: ids,
    // Every node of the flow is in the layout.
    placeOf: (id) => places.get(id) as Place,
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
  const isFitted = useRef(false);
  useEffect(() => { if (ids.length && !isFitted.current) { isFitted.current = true; plane.fit(); } }, [ids.length > 0]);
  const placed = flow.nodes.filter((node) => node.kind === "block" && (node.map_x != null || node.map_y != null));
  const tidy = () => Promise.all(placed.map((node) => api.story.lines.save({ id: node.line_id, map_x: null, map_y: null })))
    .then(() => { onChanged(); showBanner.done(t("laid the flow out again")); }).catch((e) => showBanner.error(e));
  return { ids, byId, card, setCard, plane, placed, tidy };
}

function FlowBar({ hasPlaced, onTidy, onFit }: { hasPlaced: boolean; onTidy: () => void; onFit: () => void }): JSX.Element {
  return (
    <div class="cat-row story-map-bar">
      <span class="hint">{t("a node is a run of lines; the words are edited in the script")}</span>
      <span class="grow"></span>
      <span class="story-legend"><i class="data"></i>{t("a choice")}</span>
      <span class="story-legend"><i class="next"></i>{t("on to the next")}</span>
      <span class="story-legend"><i class="jump"></i>{t("a jump to another dialog")}</span>
      <button type="button" class="btn tonal small" onClick={onTidy} disabled={!hasPlaced}>{t("tidy")}</button>
      <button type="button" class="btn tonal small" onClick={onFit}>{t("fit")}</button>
    </div>
  );
}

type FlowState = ReturnType<typeof useFlow>;

// A node's classes and its place on the plane.
function nodeLook(node: FlowNode, place: Place, isLit: boolean, isMoving: boolean): { className: string; style: string } {
  const className = "story-node " + node.kind + (isLit ? " on" : "") + (node.start ? " start" : "") + (isMoving ? " moving" : "");
  const style = `left:${place.x}px;top:${place.y}px;width:${NODE_W}px;min-height:${node.kind === "block" ? NODE_H : 0}px`;
  return { className, style };
}

// The plane's contents: the edges, the nodes, and the open block's card.
function FlowContent({ props, state }: { props: DialogFlowProps; state: FlowState }): JSX.Element {
  const { data, picked, onPick, onOpenLine, onOpenDialog } = props;
  const { ids, byId, card, setCard, plane } = state;
  const { at, view, moving } = plane;
  const width = Math.max(...ids.map((id) => at(id).x + NODE_W)) + PAD * 2;
  const height = Math.max(...ids.map((id) => at(id).y + NODE_H)) + PAD * 2;
  const chosen = card ? byId.get(card) : null;
  const chosenPlace = chosen ? at(chosen.id) : null;
  return (
    <div class="story-plane-in" style={`transform:translate(${view.x}px, ${view.y}px) scale(${view.zoom});width:${width}px;height:${height}px`}>
      <FlowEdges flow={data.flow} at={at} width={width} height={height} />
      {data.flow.nodes.map((node) => {
        const isLit = node.id === picked || node.id === card;
        return <FlowNodeView key={node.id} node={node} {...nodeLook(node, at(node.id), isLit, !!moving && moving.id === node.id)} isLit={isLit}
          onDown={(e) => plane.nodeDown(e, node.id)} onOpenDialog={onOpenDialog}
          onToggle={() => { setCard(card === node.id ? null : node.id); onPick(node.id); }} />;
      })}
      {chosen && chosen.kind === "block" && chosenPlace && <BlockCard node={chosen} place={chosenPlace} onClose={() => setCard(null)} onOpenLine={onOpenLine} />}
    </div>
  );
}

export function DialogFlow(props: DialogFlowProps): JSX.Element {
  const { beside = false } = props;
  const state = useFlow(props);
  const { plane } = state;
  if (state.ids.length === 0) {
    return <EmptyState inline icon={IconQuote} title={t("nothing to draw yet")}>{t("Write a line in the script; the flow draws its blocks and the choices between them.")}</EmptyState>;
  }
  return (
    <div class={"story-map story-flow" + (beside ? " beside" : "")} aria-label={t("the flow")}>
      {!beside && <FlowBar hasPlaced={state.placed.length > 0} onTidy={state.tidy} onFit={plane.fit} />}
      <div class="story-plane" ref={plane.planeRef} {...plane.planeProps}>
        <FlowContent props={props} state={state} />
        {!beside && <span class="story-plane-hint hint">{t("drag a block to place it (kept) · drag the plane to pan · the wheel zooms · click a block for its card")}</span>}
      </div>
    </div>
  );
}
