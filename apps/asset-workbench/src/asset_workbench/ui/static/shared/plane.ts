// A plane that pans and zooms, with nodes dragged on it (the story's map and a dialog's flow;
// story canvas 2026-10-29, 1E and 3E). The wheel zooms at the pointer, a drag on the plane pans,
// a drag on a node moves it and `onMoved(id, x, y)` keeps where it landed, a click on a node is
// `onPick(id)`, a click on the plane `onClear()`. `fit()` shows every node. The board's pan and
// zoom arithmetic, reused as code; what the nodes are and how they are laid out is the caller's.
//
//   const { planeRef, planeProps, nodeDown, view, at, fit, moving } = usePlane({...});
//   <div ref={planeRef} {...planeProps}><div style={`transform:translate(${view.x}px, ...)`}>
//     <div onPointerDown={(e) => nodeDown(e, id)} style={`left:${at(id).x}px;...`}>…
//
// `placeOf(id)` is where a node sits by its data; `at(id)` adds the drag in flight. `node` is
// the size every node is drawn at (edges and fit use it), `pad` the room fit leaves around them.

import { useRef, useState } from "../vendor/hooks.module.js";
import { clamp } from "../lib/format.js";
import { useWheelZoom } from "../lib/view.js";

export type Place = { x: number; y: number };
export type PlaneView = { x: number; y: number; zoom: number };
type Size = { w: number; h: number };
type Moving = { id: string; x: number; y: number };
type Callbacks = {
  view: PlaneView;
  onMoved: (id: string, x: number, y: number) => unknown;
  onPick: (id: string) => void;
  onClear: () => void;
};
// A press in flight: the node pressed (null for the plane), where it started, and whether it has
// gone far enough to be a drag.
type Drag = { id: string | null; startX: number; startY: number; from: Place | null; view: PlaneView; hasMoved: boolean };

type PlaneOptions = {
  nodes: string[];
  placeOf: (id: string) => Place;
  node: Size;
  pad: Place;
  onMoved: Callbacks["onMoved"];
  onPick: Callbacks["onPick"];
  onClear: Callbacks["onClear"];
  ready?: boolean;
  zoomMin?: number;
  zoomMax?: number;
};

// The view that shows every place, each `node` big, `pad` around them, in a plane `width` × `height`.
function viewFitting(places: Place[], node: Size, pad: Place, width: number, height: number, zoomMin: number): PlaneView {
  const minX = Math.min(...places.map((place) => place.x)) - pad.x;
  const minY = Math.min(...places.map((place) => place.y)) - pad.y;
  const spanX = Math.max(...places.map((place) => place.x)) + node.w + pad.x - minX;
  const spanY = Math.max(...places.map((place) => place.y)) + node.h + pad.y - minY;
  const zoom = clamp(Math.min(width / spanX, height / spanY), zoomMin, 1);
  return { zoom, x: (width - spanX * zoom) / 2 - minX * zoom, y: (height - spanY * zoom) / 2 - minY * zoom };
}

const DRAG_FROM = 4; // px a press travels before it is a drag

// Where a dragged node lands, the pointer at (clientX, clientY).
const landing = (drag: Drag, clientX: number, clientY: number): Place => ({
  x: Math.round((drag.from as Place).x + (clientX - drag.startX) / drag.view.zoom),
  y: Math.round((drag.from as Place).y + (clientY - drag.startY) / drag.view.zoom),
});

// A press on a node or the plane, then a move (dragging the node or panning) or a click.
function usePlaneDrag(at: (id: string) => Place, live: { current: Callbacks }, setView: (view: PlaneView) => void,
  setMoving: (moving: Moving | null) => void) {
  const dragRef = useRef<Drag | null>(null);
  const down = (event: PointerEvent, id: string | null = null) => {
    if (event.button !== 0) return;
    event.stopPropagation();
    (event.currentTarget as Element).setPointerCapture(event.pointerId);
    dragRef.current = { id, startX: event.clientX, startY: event.clientY, from: id ? at(id) : null, view: live.current.view, hasMoved: false };
  };
  const move = (event: PointerEvent) => {
    const drag = dragRef.current;
    if (!drag) return;
    const dx = event.clientX - drag.startX;
    const dy = event.clientY - drag.startY;
    if (!drag.hasMoved && Math.hypot(dx, dy) < DRAG_FROM) return;
    drag.hasMoved = true;
    if (drag.id) setMoving({ id: drag.id, ...landing(drag, event.clientX, event.clientY) });
    else setView({ ...drag.view, x: drag.view.x + dx, y: drag.view.y + dy });
  };
  const up = (event: PointerEvent) => {
    const drag = dragRef.current;
    dragRef.current = null;
    if (!drag) return;
    if (drag.id && drag.hasMoved) {
      const { x, y } = landing(drag, event.clientX, event.clientY);
      Promise.resolve(live.current.onMoved(drag.id, x, y)).finally(() => setMoving(null));
    } else if (drag.id) live.current.onPick(drag.id);
    else if (!drag.hasMoved) live.current.onClear();
  };
  return { down, move, up };
}

export function usePlane({ nodes, placeOf, node, pad, onMoved, onPick, onClear, ready = true, zoomMin = 0.25, zoomMax = 2.5 }: PlaneOptions) {
  const [view, setView] = useState<PlaneView>({ x: 0, y: 0, zoom: 1 });
  // While a node is dragged: its id and the place it is at now (kept when let go).
  const [moving, setMoving] = useState<Moving | null>(null);
  const planeRef = useRef<HTMLDivElement | null>(null);
  const live = useRef<Callbacks>({ view, onMoved, onPick, onClear });
  live.current = { view, onMoved, onPick, onClear };
  const at = (id: string): Place => (moving && moving.id === id ? moving : placeOf(id));
  useWheelZoom(planeRef, { view, onView: setView, min: zoomMin, max: zoomMax }, [ready]);
  const { down, move, up } = usePlaneDrag(at, live, setView, setMoving);

  const fit = () => {
    const plane = planeRef.current;
    if (!plane || nodes.length === 0) return;
    setView(viewFitting(nodes.map(at), node, pad, plane.clientWidth, plane.clientHeight, zoomMin));
  };

  return {
    planeRef,
    view,
    moving,
    at,
    fit,
    planeProps: { onPointerDown: (event: PointerEvent) => down(event), onPointerMove: move, onPointerUp: up, onPointerCancel: up },
    nodeDown: (event: PointerEvent, id: string) => down(event, id),
  };
}

type Curve = { d: string; mx: number; my: number };

// One under the other (another lane, the same column): bottom middle to top middle.
function curveDown(a: Place, b: Place, w: number, h: number): Curve {
  const isDown = b.y >= a.y;
  const x1 = a.x + w / 2;
  const x2 = b.x + w / 2;
  const y1 = isDown ? a.y + h : a.y;
  const y2 = isDown ? b.y : b.y + h;
  const dy = Math.max(30, Math.abs(y2 - y1) / 2) * (isDown ? 1 : -1);
  return { d: `M ${x1} ${y1} C ${x1} ${y1 + dy}, ${x2} ${y2 - dy}, ${x2} ${y2}`, mx: (x1 + x2) / 2, my: (y1 + y2) / 2 };
}

// Side by side: right middle to left middle (or the reverse, when the second is to the left).
function curveAcross(a: Place, b: Place, w: number, h: number): Curve {
  const isForward = b.x >= a.x;
  const x1 = isForward ? a.x + w : a.x;
  const x2 = isForward ? b.x : b.x + w;
  const y1 = a.y + h / 2;
  const y2 = b.y + h / 2;
  const dx = Math.max(40, Math.abs(x2 - x1) / 2) * (isForward ? 1 : -1);
  return { d: `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`, mx: (x1 + x2) / 2, my: (y1 + y2) / 2 };
}

// A curve between two nodes of size `w` × `h`, as an SVG path and its middle point for the label.
export function curve(a: Place, b: Place, w: number, h: number): Curve {
  return Math.abs(b.x - a.x) >= w * 0.75 ? curveAcross(a, b, w, h) : curveDown(a, b, w, h);
}
