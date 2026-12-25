// A plane that pans and zooms, with nodes dragged on it (the story's map and a dialog's flow;
// story canvas 2026-10-29, 1E and 3E). The wheel zooms at the pointer, a drag on the plane pans,
// a drag on a node moves it and `onMoved(id, x, y)` keeps where it landed, a click on a node is
// `onPick(id)`, a click on the plane `onClear()`. `fit()` shows every node. The board's pan and
// zoom arithmetic, reused as code; what the nodes are and how they are laid out is the caller's.
// A plane may also select (`selection`, `onSelect`: shift-drag a box, the board's `.bd-box`) and
// relate (`onRelate`, `relateDown` on the board's `.bd-relate` dot, its `.bd-ghost` line while it
// is drawn); the drags themselves are plane_drag.ts's, the drawn parts plane_parts.tsx's.
//
//   const { planeRef, planeProps, nodeDown, view, at, fit, moving } = usePlane({...});
//   <div ref={planeRef} {...planeProps}><div style={`transform:translate(${view.x}px, ...)`}>
//     <div onPointerDown={(e) => nodeDown(e, id)} style={`left:${at(id).x}px;...`}>…
//
// `placeOf(id)` is where a node sits by its data; `at(id)` adds the drag in flight. `node` is
// the size every node is drawn at (edges and fit use it), `pad` the room fit leaves around them.

import { useRef, useState } from "../vendor/hooks.module.js";
import { clamp } from "../lib/format.js";
import { useElementSize, useLatest } from "../lib/hooks.js";
import { pointIn, useWheelZoom } from "../lib/view.js";
import type { Size } from "../lib/view.js";
import { usePlaneDrag } from "./plane_drag.js";
import type { Ghost, Moving, PlaneLive } from "./plane_drag.js";
import type { Frame, Place, PlaneView } from "./plane_geometry.js";

export { inside } from "./plane_geometry.js";
export type { Frame, Place };

type PlaneOptions = {
  nodes: string[];
  placeOf: (id: string) => Place;
  node: Size;
  pad: Place;
  onMoved: PlaneLive["onMoved"];
  onPick: PlaneLive["onPick"];
  onClear: PlaneLive["onClear"];
  // A plane that selects: shift-click a node in or out, shift-drag a box round nodes; a node
  // dragged takes the rest of the selection with it.
  selection?: ReadonlySet<string> | null;
  onSelect?: PlaneLive["onSelect"];
  // A plane that relates: `relateDown` on a node's dot draws a line to the node it is let go over.
  onRelate?: PlaneLive["onRelate"];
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

// Where a node is drawn: where its data puts it, or, while it is dragged, where the drag took it.
const placeWhile = (moving: Moving | null, placeOf: (id: string) => Place, id: string): Place => {
  if (!moving || !moving.ids.includes(id)) return placeOf(id);
  const from = placeOf(id);
  return { x: from.x + moving.dx, y: from.y + moving.dy };
};

export function usePlane(options: PlaneOptions) {
  const { nodes, placeOf, node, pad, zoomMin = 0.25, zoomMax = 2.5 } = options;
  const [view, setView] = useState<PlaneView>({ x: 0, y: 0, zoom: 1 });
  const [moving, setMoving] = useState<Moving | null>(null);
  const [box, setBox] = useState<Frame | null>(null);
  const [ghost, setGhost] = useState<Ghost | null>(null);
  const planeRef = useRef<HTMLDivElement | null>(null);
  const live = useLatest<PlaneLive>({ ...options, view, selection: options.selection ?? null });
  const at = (id: string): Place => placeWhile(moving, placeOf, id);
  // A point on the screen as a point on the plane.
  const toPlane = (e: { clientX: number; clientY: number }): Place => {
    const rect = (planeRef.current as HTMLDivElement).getBoundingClientRect(); // a press reaches only a drawn plane
    return pointIn(view, rect, e.clientX, e.clientY);
  };
  // A plane may be drawn only once there is a node (an empty state stands there before): it is
  // listened to and measured again when the first one comes.
  const hasNodes = nodes.length > 0;
  useWheelZoom(planeRef, { view, onView: setView, min: zoomMin, max: zoomMax }, [hasNodes]);
  const size = useElementSize(planeRef, [hasNodes]);
  const drag = usePlaneDrag(live, at, toPlane, { setView, setMoving, setBox, setGhost });
  const fit = () => {
    const plane = planeRef.current;
    if (!plane || nodes.length === 0) return;
    setView(viewFitting(nodes.map(at), node, pad, plane.clientWidth, plane.clientHeight, zoomMin));
  };
  return {
    planeRef, view, setView, size, moving, box, ghost, at, fit, toPlane,
    planeProps: { onPointerDown: drag.down, onPointerMove: drag.move, onPointerUp: drag.up, onPointerCancel: drag.up },
    nodeDown: drag.nodeDown,
    relateDown: drag.relateDown,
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
