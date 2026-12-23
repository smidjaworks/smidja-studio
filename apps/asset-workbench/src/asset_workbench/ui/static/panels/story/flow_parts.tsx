// A dialog flow's parts (flow.tsx): its edges and their labels, a node (a block of lines, a jump
// to another dialog, or a stub for a name that is not there), and the card a picked block opens.

import type { JSX } from "preact";
import { t, tn } from "../../lib/i18n.js";
import { OwedChip } from "../../shared/owed.js";
import { curve } from "../../shared/plane.js";
import { ArrowMarker, PlanePop } from "../../shared/plane_parts.js";
import type { Place } from "../../shared/plane.js";
import { GLYPH, NODE_H, NODE_W } from "./flow_model.js";
import type { DialogView, FlowEdge, FlowNode } from "./model.js";

type PlaceAt = (id: string) => Place;

const edgeKey = (edge: FlowEdge, index: number): string => `${edge.from}>${edge.to}#${index}`;

type EdgesProps = { flow: DialogView["flow"]; at: PlaceAt; width: number; height: number };

// The edges drawn (a choice, on to the next, a jump), then the labels of all but "next".
export function FlowEdges({ flow, at, width, height }: EdgesProps): JSX.Element {
  const edgeOf = (edge: FlowEdge) => { const a = at(edge.from); const b = at(edge.to); return a && b ? curve(a, b, NODE_W, NODE_H) : null; };
  return (
    <>
      <svg class="story-edges" width={width} height={height} aria-hidden="true">
        <defs>
          <ArrowMarker id="story-flow-arrow" />
        </defs>
        {flow.edges.map((edge, index) => { const drawn = edgeOf(edge); return drawn && <path key={edgeKey(edge, index)} class={"story-edge " + edge.kind} d={drawn.d} marker-end="url(#story-flow-arrow)" />; })}
      </svg>
      {flow.edges.map((edge, index) => {
        if (edge.kind === "next") return null;
        const drawn = edgeOf(edge);
        return drawn && <span key={"l" + edgeKey(edge, index)} class={"story-edge-label " + edge.kind} style={`left:${drawn.mx}px;top:${drawn.my}px`}>
          {edge.kind === "choice" ? `“${edge.text}”` : `→ ${edge.text}`}{edge.condition && <i>{t("if {condition}", { condition: edge.condition })}</i>}</span>;
      })}
    </>
  );
}

type NodeProps = {
  node: FlowNode;
  className: string;
  style: string;
  isLit: boolean;
  onDown: (event: PointerEvent) => void;
  onToggle: () => void;
  onOpenDialog: (id: string) => void;
};

// A jump to another dialog (open it), or a stub for a label or dialog that is not there.
function StubNode({ node, className, style, onDown, onOpenDialog }: NodeProps): JSX.Element {
  return (
    <div class={className} style={style} onPointerDown={onDown}>
      <span class="story-node-title"><b class="mono">{node.kind === "jump" ? "→" : "?"}</b><b>{node.label}</b></span>
      {node.kind === "jump"
        ? <span class="story-node-line"><span class="hint">{t("another dialog")}</span><span class="grow"></span><button type="button" class="btn text small" onClick={(e) => { e.stopPropagation(); if (node.dialog_id) onOpenDialog(node.dialog_id); }}>{t("open")}</button></span>
        : <span class="chip danger">{t("no label or dialog of that name")}</span>}
    </div>
  );
}

// A block's foot: how many choices it offers, and whether it ends (and what it gives).
function BlockFoot({ node }: { node: FlowNode }): JSX.Element | null {
  const choices = node.choices ?? 0;
  const foot = node.foot;
  if (!(choices > 0 || foot?.end)) return null;
  return (
    <span class="story-node-foot">
      {choices > 0 && <span class="chip info">{tn(choices, "{n} choice", "{n} choices")}</span>}
      {foot?.end && <span class="hint">{t("ends")}{foot.gives.length ? ` · ${t("gives {flags}", { flags: foot.gives.join(", ") })}` : ""}</span>}
    </span>
  );
}

// A block: its label, how many lines, its state changes, the first and last line, its foot.
export function FlowNodeView(props: NodeProps): JSX.Element {
  const { node, className, style, isLit, onDown, onToggle } = props;
  if (node.kind !== "block") return <StubNode {...props} />;
  const lines = node.lines ?? 0;
  return (
    <div class={className} style={style} role="button" tabIndex={0} aria-pressed={isLit}
      onPointerDown={onDown} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onToggle(); } }}>
      <span class="story-node-title"><b class="mono">{node.start ? t("start") : `== ${node.label}`}</b><span class="hint">{tn(lines, "{n} line", "{n} lines")}</span><span class="grow"></span><OwedChip count={node.owed ?? 0} /></span>
      {(node.states || []).length > 0 && <span class="story-node-line wrap">{(node.states || []).map((state, index) => <span key={index} class="chip">{GLYPH[state.what] || ""} {state.text}</span>)}</span>}
      {node.first && <span class="story-node-line said"><b>{node.first.speaker}</b> {node.first.text}</span>}
      {lines > 2 && <span class="story-node-line hint">{tn(lines - 2, "… {n} more", "… {n} more")}</span>}
      {node.last && <span class="story-node-line said"><b>{node.last.speaker}</b> {node.last.text}</span>}
      <BlockFoot node={node} />
    </div>
  );
}

type BlockCardProps = { node: FlowNode; place: Place; onClose: () => void; onOpenLine: (lineId: string) => void };

// The picked block's card: its lines and what it owes, and the way into the script.
export function BlockCard({ node, place, onClose, onOpenLine }: BlockCardProps): JSX.Element {
  const name = node.start ? t("start") : node.label;
  return (
    <PlanePop name={name} place={place} nodeWidth={NODE_W} onClose={onClose}
      facts={<span class="mono hint">{tn(node.lines ?? 0, "{n} line", "{n} lines")} · {tn(node.owed ?? 0, "{n} owed", "{n} owed")}</span>}>
      <div class="cat-row">
        <button type="button" class="btn filled small" onClick={() => { onClose(); if (node.line_id) onOpenLine(node.line_id); }}>{t("open in the script")}</button>
      </div>
    </PlanePop>
  );
}
