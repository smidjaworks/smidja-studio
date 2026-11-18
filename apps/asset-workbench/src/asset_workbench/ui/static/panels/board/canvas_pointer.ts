// The canvas' pointer (canvas.tsx): a press on a thing selects it (shift adds) and drags the
// selection with the members of a selected group; a group is taken by its title; a press on the
// plane draws a box that selects what it touches; space, or the middle button, pans. A selected
// thing's corner handle resizes it and the dot on its right draws a relation to whatever it is
// let go over. While the pen is held a press draws instead: a stroke goes to `onStroke` when let
// go (shift: a straight line), and the eraser calls `onErase` as it goes (alt: cut).

import { useRef, useState } from "../../vendor/hooks.module.js";
import type { View } from "../../lib/view.js";
import { inside, membersOf, overlaps } from "./model.js";
import type { BoardDoc, BoardItem, Frame, Point, Stroke } from "./model.js";
import { isContainer, kindFor } from "./kinds.js";
import type { CastRead } from "./cast.js";
import { SIZES, thin } from "./ink_model.js";
import type { PenState } from "./ink.js";

// The frames a drag changes, by item id.
export type FrameMap = Record<string, Partial<Frame>>;

export type PointerOptions = {
  doc: BoardDoc;
  view: View;
  onView: (view: View) => void;
  selection: ReadonlySet<string>;
  onSelect: (ids: ReadonlySet<string>, edge: string | null) => void;
  editing: string | null;
  pen: PenState | null;
  isPanning: boolean;
  onBegin: () => void;
  onItems: (frames: FrameMap) => void;
  onDone: (mode: string) => void;
  onRelate: (from: string, to: string) => void;
  onStroke: (points: number[], pressure: number[] | null) => void;
  onErase: (point: Point, reach: number, cut: boolean, isFirst: boolean) => void;
  // The board's catalog, which a card's height is worked out from (kinds.tsx, `tall`).
  cast: CastRead | null;
};

type Drag =
  | { mode: "pan"; sx: number; sy: number; vx: number; vy: number }
  | { mode: "erase"; last: Point }
  | { mode: "ink"; points: number[]; pressure: number[] | null; straight?: boolean }
  | { mode: "box"; p: Point; add: boolean; before: ReadonlySet<string> }
  | { mode: "move"; p: Point; from: { id: string; x: number; y: number }[]; moved: boolean }
  | { mode: "resize"; p: Point; item: BoardItem; moved: boolean }
  | { mode: "relate"; from: string };

export type Ghost = { from: BoardItem; to: Point };

// What is under a point: a thing other than a container first, then the smallest container.
function hit(items: ReadonlyArray<BoardItem>, p: Point, except: string): BoardItem | null {
  const things = items.filter((it) => !isContainer(it) && it.id !== except && inside(p, it));
  if (things.length) return things[things.length - 1];
  const groups = items.filter((it) => isContainer(it) && it.id !== except && inside(p, it));
  groups.sort((a, b) => a.w * a.h - b.w * b.h);
  return groups[0] || null;
}

// What a box touches: a group whole inside it, anything else it overlaps.
const touchedBy = (items: ReadonlyArray<BoardItem>, box: Frame): BoardItem[] =>
  items.filter((it) => (isContainer(it) ? inside({ x: it.x, y: it.y }, box) && inside({ x: it.x + it.w, y: it.y + it.h }, box) : overlaps(it, box)));

// The selection after a press on `id`: shift toggles it, else it alone unless already in.
function chosenAfter(selection: ReadonlySet<string>, id: string, isAdding: boolean): ReadonlySet<string> {
  if (isAdding) {
    const chosen = new Set(selection);
    if (chosen.has(id)) chosen.delete(id); else chosen.add(id);
    return chosen;
  }
  return selection.has(id) ? selection : new Set([id]);
}

// The ids a move drags: the chosen, and what the chosen groups hold.
function movingOf(items: ReadonlyArray<BoardItem>, byId: Map<string, BoardItem>, chosen: ReadonlySet<string>): { id: string; x: number; y: number }[] {
  const moving = new Set(chosen);
  for (const id of chosen) if (isContainer(byId.get(id))) for (const member of membersOf(items, id)) moving.add(member.id);
  return [...moving].map((id) => byId.get(id)).filter((it): it is BoardItem => !!it).map((it) => ({ id: it.id, x: it.x, y: it.y }));
}

// A stroke's points as it is let go: thinned, or with a pen tablet's pressure when it moved.
function finished(drag: Extract<Drag, { mode: "ink" }>, end: Point, zoom: number): [number[], number[] | null] {
  const raw = drag.straight ? [drag.points[0], drag.points[1], end.x, end.y] : drag.points;
  const pressure = drag.straight ? null : drag.pressure;
  // Pressure is kept only when it moved (a pen tablet's); thinned strokes keep none of it.
  const varies = !!pressure && pressure.some((value) => Math.abs(value - pressure[0]) > 0.05);
  return [varies ? raw.map((value) => Math.round(value * 10) / 10) : thin(raw, 0.6 / zoom),
    varies && pressure ? pressure.map((value) => Math.round(value * 100) / 100) : null];
}

type Where = (e: { clientX: number; clientY: number }) => Point;

// What a press, a move and a let-go share: the options, the drag under way, where a pointer is on
// the board, and what the drag draws while it lasts.
type DragParts = {
  options: PointerOptions;
  dragRef: { current: Drag | null };
  point: Where;
  capture: (e: PointerEvent) => void;
  setWet: (update: Stroke | null | ((wet: Stroke | null) => Stroke | null)) => void;
  setBox: (box: Frame | null) => void;
  setGhost: (update: Ghost | null | ((ghost: Ghost | null) => Ghost | null)) => void;
};

// The canvas' presses, drags and lets-go, and what they draw while they last: the box, the
// relation's ghost line and the wet stroke.
export function useCanvasPointer(options: PointerOptions) {
  const { doc, view } = options;
  const stageRef = useRef<HTMLDivElement | null>(null);
  const dragRef = useRef<Drag | null>(null);
  const [box, setBox] = useState<Frame | null>(null);
  const [ghost, setGhost] = useState<Ghost | null>(null);
  // The stroke being drawn, in board units, until it is let go.
  const [wet, setWet] = useState<Stroke | null>(null);
  const byId = new Map(doc.items.map((it) => [it.id, it]));
  const stage = () => stageRef.current as HTMLDivElement; // the stage is drawn whenever its handlers can run
  const point: Where = (e) => {
    const rect = stage().getBoundingClientRect();
    return { x: (e.clientX - rect.left - view.x) / view.zoom, y: (e.clientY - rect.top - view.y) / view.zoom };
  };
  const capture = (e: PointerEvent) => stage().setPointerCapture(e.pointerId);
  const parts: DragParts = { options, dragRef, point, capture, setWet, setBox, setGhost };
  const presses = usePresses(parts, byId);
  const move = useDragMove(parts);
  const up = letGo(parts);
  return { stageRef, byId, point, box, ghost, wet, ...presses, move, up };
}

// A press on the plane: a pan, the eraser, the pen, or a box that selects.
function pressOnPlane({ options, dragRef, point, capture, setWet, setBox }: DragParts, e: PointerEvent): void {
  const { view, selection, onSelect, pen, isPanning } = options;
  if (e.button === 2) return;
  capture(e);
  if (isPanning || e.button === 1) {
    dragRef.current = { mode: "pan", sx: e.clientX, sy: e.clientY, vx: view.x, vy: view.y };
    return;
  }
  const p = point(e);
  if (pen?.tool === "eraser") {
    dragRef.current = { mode: "erase", last: p };
    options.onErase(p, 8 / view.zoom, e.altKey, true);
    return;
  }
  if (pen) {
    dragRef.current = { mode: "ink", points: [p.x, p.y], pressure: e.pointerType === "pen" ? [e.pressure] : null };
    setWet({ pen: pen.tool, colour: pen.colour, size: SIZES[pen.tool][pen.size], points: [p.x, p.y] });
    return;
  }
  const isAdding = e.shiftKey;
  dragRef.current = { mode: "box", p, add: isAdding, before: isAdding ? selection : new Set() };
  if (!isAdding) onSelect(new Set(), null);
  setBox({ x: p.x, y: p.y, w: 0, h: 0 });
}

// The presses: on the plane, on a thing, on a thing's corner handle and on its relation dot.
function usePresses(parts: DragParts, byId: Map<string, BoardItem>) {
  const { options, dragRef, point, capture, setGhost } = parts;
  const { doc, selection, onSelect, editing, pen, isPanning } = options;
  const pressPlane = (e: PointerEvent) => pressOnPlane(parts, e);
  const pressItem = (item: BoardItem) => (e: PointerEvent) => {
    if (e.button === 2 || editing === item.id) return;
    e.stopPropagation();
    if (isPanning || e.button === 1 || pen) { pressPlane(e); return; }
    capture(e);
    const chosen = chosenAfter(selection, item.id, e.shiftKey);
    onSelect(chosen, null);
    dragRef.current = { mode: "move", p: point(e), from: movingOf(doc.items, byId, chosen), moved: false };
  };
  const pressResize = (item: BoardItem) => (e: PointerEvent) => {
    e.stopPropagation();
    capture(e);
    dragRef.current = { mode: "resize", p: point(e), item: { ...item }, moved: false };
  };
  const pressRelate = (item: BoardItem) => (e: PointerEvent) => {
    e.stopPropagation();
    capture(e);
    dragRef.current = { mode: "relate", from: item.id };
    setGhost({ from: item, to: point(e) });
  };
  return { pressPlane, pressItem, pressResize, pressRelate };
}

// A drag let go: the stroke is kept, the box goes, a relation is drawn to what is under it, a move
// or a resize is done.
function letGo({ options, dragRef, point, setWet, setBox, setGhost }: DragParts) {
  const { doc, view } = options;
  return (e: PointerEvent) => {
    const drag = dragRef.current;
    dragRef.current = null;
    if (!drag) return;
    if (drag.mode === "ink") {
      setWet(null);
      options.onStroke(...finished(drag, point(e), view.zoom));
      return;
    }
    if (drag.mode === "erase") return;
    if (drag.mode === "box") setBox(null);
    if (drag.mode === "relate") {
      setGhost(null);
      const target = hit(doc.items, point(e), drag.from);
      if (target) options.onRelate(drag.from, target.id);
    }
    if ((drag.mode === "move" || drag.mode === "resize") && drag.moved) options.onDone(drag.mode);
  };
}

// The stroke's points as the pointer moves (each coalesced step a pen tablet gives), and what is
// shown of it: shift draws a straight line from where it started.
function inkAlong(drag: Extract<Drag, { mode: "ink" }>, e: PointerEvent, p: Point, point: Where, zoom: number): number[] {
  const steps = e.getCoalescedEvents?.() || [];
  for (const step of steps.length ? steps : [e]) {
    const q = point(step);
    const n = drag.points.length;
    if (Math.hypot(q.x - drag.points[n - 2], q.y - drag.points[n - 1]) * zoom < 1) continue;
    drag.points.push(q.x, q.y);
    if (drag.pressure) drag.pressure.push(step.pressure);
  }
  drag.straight = e.shiftKey;
  return drag.straight ? [drag.points[0], drag.points[1], p.x, p.y] : drag.points.slice();
}

// The eraser along the way from the last point, so a quick swipe misses nothing.
function eraseAlong(drag: Extract<Drag, { mode: "erase" }>, e: PointerEvent, p: Point, zoom: number, onErase: PointerOptions["onErase"]): void {
  const reach = 8 / zoom;
  const steps = Math.max(1, Math.ceil(Math.hypot(p.x - drag.last.x, p.y - drag.last.y) / reach));
  for (let i = 1; i <= steps; i++) {
    onErase({ x: drag.last.x + ((p.x - drag.last.x) * i) / steps, y: drag.last.y + ((p.y - drag.last.y) * i) / steps }, reach, e.altKey, false);
  }
  drag.last = p;
}

// A move or a resize as the pointer moves: nothing until it has gone a few pixels.
function framesAlong(drag: Extract<Drag, { mode: "move" | "resize" }>, e: PointerEvent, p: Point, options: PointerOptions): void {
  const { view, onBegin, onItems, cast } = options;
  const dx = p.x - drag.p.x;
  const dy = p.y - drag.p.y;
  if (!drag.moved && Math.abs(dx) + Math.abs(dy) < 3 / view.zoom) return;
  if (!drag.moved) onBegin();
  drag.moved = true;
  if (drag.mode === "move") {
    onItems(Object.fromEntries(drag.from.map((f) => [f.id, { x: Math.round(f.x + dx), y: Math.round(f.y + dy) }])));
    return;
  }
  onItems({ [drag.item.id]: resized(drag.item, dx, dy, e.shiftKey, cast) });
}

// A thing's size as its handle is dragged: a kind that keeps its shape does (shift: free), one
// as tall as its content (kinds.tsx, `tall`) changes its width only and is as high as that takes.
function resized(it: BoardItem, dx: number, dy: number, isFree: boolean, cast: CastRead | null): Partial<Frame> {
  const kind = kindFor(it);
  const w = Math.round(Math.max(24, it.w + dx));
  if (kind.tall) return { w, h: kind.tall({ ...it, w }, cast) ?? it.h };
  const h = kind.keepsShape && !isFree ? (w * it.h) / it.w : it.h + dy;
  return { w, h: Math.round(Math.max(24, h)) };
}

// What a drag does as the pointer moves, by its mode.
function useDragMove({ options, dragRef, point, setWet, setBox, setGhost }: DragParts) {
  const { doc, view, onView, onSelect, onErase } = options;
  const boxMove = (drag: Extract<Drag, { mode: "box" }>, p: Point) => {
    const box = { x: Math.min(drag.p.x, p.x), y: Math.min(drag.p.y, p.y), w: Math.abs(p.x - drag.p.x), h: Math.abs(p.y - drag.p.y) };
    setBox(box);
    onSelect(new Set([...drag.before, ...touchedBy(doc.items, box).map((it) => it.id)]), null);
  };
  return (e: PointerEvent) => {
    const drag = dragRef.current;
    if (!drag) return;
    if (drag.mode === "pan") {
      onView({ ...view, x: drag.vx + e.clientX - drag.sx, y: drag.vy + e.clientY - drag.sy });
      return;
    }
    const p = point(e);
    if (drag.mode === "ink") { const shown = inkAlong(drag, e, p, point, view.zoom); setWet((was) => was && { ...was, points: shown }); }
    else if (drag.mode === "erase") eraseAlong(drag, e, p, view.zoom, onErase);
    else if (drag.mode === "box") boxMove(drag, p);
    else if (drag.mode === "relate") setGhost((was) => was && { ...was, to: p });
    else framesAlong(drag, e, p, options);
  };
}
