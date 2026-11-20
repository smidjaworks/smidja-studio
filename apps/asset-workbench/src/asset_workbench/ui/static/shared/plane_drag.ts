// The presses and drags on a plane (plane.ts): a node dragged (with the rest of the selection when
// it is in one), the plane panned, a box drawn round nodes (shift, when the plane selects), and a
// tie drawn from a node's relate dot to the node it is let go over (when the plane relates). A
// press on a node that does not travel is a pick (shift: in or out of the selection), on the plane
// a clear.

import { useRef } from "../vendor/hooks.module.js";
import { boxBetween, overlaps } from "./plane_geometry.js";
import type { Frame, Place, PlaneView } from "./plane_geometry.js";

// While nodes are dragged: the one pressed and where it is now, how far they all went, and which.
export type Moving = { id: string; x: number; y: number; dx: number; dy: number; ids: string[] };
// While a tie is drawn: the node it starts at, the pointer on the plane, and the node under it.
export type Ghost = { from: string; to: Place; over: string | null };

// What a drag reads as it goes, kept current on every render.
export type PlaneLive = {
  view: PlaneView;
  nodes: string[];
  node: { w: number; h: number };
  placeOf: (id: string) => Place;
  selection: ReadonlySet<string> | null;
  onMoved: (id: string, x: number, y: number) => unknown;
  onPick: (id: string) => void;
  onClear: () => void;
  onSelect?: (ids: ReadonlySet<string>) => void;
  onRelate?: (from: string, to: string, at: Place) => void;
};

type Drag =
  | { mode: "node"; id: string; from: Record<string, Place>; startX: number; startY: number; view: PlaneView; hasMoved: boolean }
  | { mode: "pan"; startX: number; startY: number; view: PlaneView; hasMoved: boolean }
  | { mode: "box"; start: Place; before: ReadonlySet<string> }
  | { mode: "relate"; from: string };

type Setters = {
  setView: (view: PlaneView) => void;
  setMoving: (moving: Moving | null) => void;
  setBox: (box: Frame | null) => void;
  setGhost: (ghost: Ghost | null) => void;
};

type Parts = Setters & { live: { current: PlaneLive }; dragRef: { current: Drag | null }; where: (e: { clientX: number; clientY: number }) => Place };

const DRAG_FROM = 4; // px a press travels before it is a drag

// The node whose frame holds `p` (the last drawn, so the one on top), but `except`.
export function nodeAt(live: PlaneLive, at: (id: string) => Place, p: Place, except: string | null = null): string | null {
  const hits = live.nodes.filter((id) => id !== except && overlaps({ ...at(id), ...live.node }, { ...p, w: 0.01, h: 0.01 }));
  return hits.length ? hits[hits.length - 1] : null;
}

// The selection with `id` toggled.
const toggled = (selection: ReadonlySet<string> | null, id: string): ReadonlySet<string> => {
  const next = new Set(selection ?? []);
  if (next.has(id)) next.delete(id); else next.add(id);
  return next;
};

function pressNode({ live, dragRef }: Parts, e: PointerEvent, id: string): void {
  if (e.button !== 0) return;
  e.stopPropagation();
  const { selection, onSelect, placeOf, view } = live.current;
  if (e.shiftKey && onSelect) { onSelect(toggled(selection, id)); return; }
  (e.currentTarget as Element).setPointerCapture(e.pointerId);
  const ids = selection?.has(id) && selection.size > 1 ? [...selection] : [id];
  const from = Object.fromEntries(ids.map((one) => [one, placeOf(one)]));
  dragRef.current = { mode: "node", id, from, startX: e.clientX, startY: e.clientY, view, hasMoved: false };
}

function pressPlane({ live, dragRef, where, setBox }: Parts, e: PointerEvent): void {
  if (e.button !== 0 && e.button !== 1) return;
  e.stopPropagation();
  (e.currentTarget as Element).setPointerCapture(e.pointerId);
  const { selection, onSelect, view } = live.current;
  if (e.button === 0 && e.shiftKey && onSelect) {
    const start = where(e);
    dragRef.current = { mode: "box", start, before: selection ?? new Set() };
    setBox({ ...start, w: 0, h: 0 });
    return;
  }
  dragRef.current = { mode: "pan", startX: e.clientX, startY: e.clientY, view, hasMoved: false };
}

function pressRelate({ dragRef, where, setGhost }: Parts, e: PointerEvent, id: string): void {
  if (e.button !== 0) return;
  e.stopPropagation();
  (e.currentTarget as Element).setPointerCapture(e.pointerId);
  dragRef.current = { mode: "relate", from: id };
  setGhost({ from: id, to: where(e), over: null });
}

// How far a node drag went on the plane, the pointer at (clientX, clientY).
const travelled = (drag: Extract<Drag, { mode: "node" }>, e: PointerEvent): Place => ({
  x: Math.round((e.clientX - drag.startX) / drag.view.zoom),
  y: Math.round((e.clientY - drag.startY) / drag.view.zoom),
});

// A node or pan drag as the pointer moves: nothing until it has gone a few pixels.
function moveNodeOrPan({ setView, setMoving }: Parts, drag: Extract<Drag, { mode: "node" | "pan" }>, e: PointerEvent): void {
  const dx = e.clientX - drag.startX;
  const dy = e.clientY - drag.startY;
  if (!drag.hasMoved && Math.hypot(dx, dy) < DRAG_FROM) return;
  drag.hasMoved = true;
  if (drag.mode === "pan") { setView({ ...drag.view, x: drag.view.x + dx, y: drag.view.y + dy }); return; }
  const d = travelled(drag, e);
  const from = drag.from[drag.id];
  setMoving({ id: drag.id, x: from.x + d.x, y: from.y + d.y, dx: d.x, dy: d.y, ids: Object.keys(drag.from) });
}

function moveBox({ live, where, setBox }: Parts, drag: Extract<Drag, { mode: "box" }>, e: PointerEvent, at: (id: string) => Place): void {
  const box = boxBetween(drag.start, where(e));
  setBox(box);
  const { nodes, node, onSelect } = live.current;
  const touched = nodes.filter((id) => overlaps({ ...at(id), ...node }, box));
  onSelect?.(new Set([...drag.before, ...touched]));
}

// The nodes let go where they were dragged: each told to `onMoved`, then the drag forgotten.
function landNodes({ live, setMoving }: Parts, drag: Extract<Drag, { mode: "node" }>, e: PointerEvent): void {
  const d = travelled(drag, e);
  const told = Object.entries(drag.from).map(([id, from]) => live.current.onMoved(id, from.x + d.x, from.y + d.y));
  Promise.all(told).finally(() => setMoving(null));
}

function letGo(parts: Parts, drag: Drag, e: PointerEvent, at: (id: string) => Place): void {
  const { live, where, setBox, setGhost } = parts;
  if (drag.mode === "box") { setBox(null); return; }
  if (drag.mode === "relate") {
    setGhost(null);
    const target = nodeAt(live.current, at, where(e), drag.from);
    if (target) live.current.onRelate?.(drag.from, target, { x: e.clientX, y: e.clientY });
    return;
  }
  if (drag.mode === "node" && drag.hasMoved) landNodes(parts, drag, e);
  else if (drag.mode === "node") live.current.onPick(drag.id);
  else if (!drag.hasMoved) live.current.onClear();
}

// The plane's pointer: what a press on a node, on the plane and on a relate dot start, and what a
// move and a let-go do with the drag under way.
export function usePlaneDrag(live: { current: PlaneLive }, at: (id: string) => Place, where: Parts["where"], setters: Setters) {
  const dragRef = useRef<Drag | null>(null);
  const parts: Parts = { ...setters, live, dragRef, where };
  const move = (e: PointerEvent) => {
    const drag = dragRef.current;
    if (!drag) return;
    if (drag.mode === "box") moveBox(parts, drag, e, at);
    else if (drag.mode === "relate") { const to = where(e); setters.setGhost({ from: drag.from, to, over: nodeAt(live.current, at, to, drag.from) }); }
    else moveNodeOrPan(parts, drag, e);
  };
  const up = (e: PointerEvent) => {
    const drag = dragRef.current;
    dragRef.current = null;
    if (drag) letGo(parts, drag, e, at);
  };
  return {
    down: (e: PointerEvent) => pressPlane(parts, e),
    nodeDown: (e: PointerEvent, id: string) => pressNode(parts, e, id),
    relateDown: (e: PointerEvent, id: string) => pressRelate(parts, e, id),
    move,
    up,
  };
}
