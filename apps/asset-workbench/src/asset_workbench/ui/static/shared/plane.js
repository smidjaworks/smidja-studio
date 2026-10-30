"use strict";

// A plane that pans and zooms, with nodes dragged on it (the story's map and a dialog's flow;
// story canvas 2026-10-29, 1E and 3E). The wheel zooms at the pointer, a drag on the plane pans,
// a drag on a node moves it and `onMoved(id, x, y)` keeps where it landed, a click on a node is
// `onPick(id)`, a click on the plane `onClear()`. `fit()` shows every node. The board's pan and
// zoom arithmetic, reused as code; what the nodes are and how they are laid out is the caller's.
//
//   const { planeRef, planeProps, nodeDown, view, at, fit, moving } = usePlane({...});
//   <div ref=${planeRef} ...${planeProps}><div style=${`transform:translate(${view.x}px, ...)`}>
//     <div onPointerDown=${(e) => nodeDown(e, id)} style=${`left:${at(id).x}px;...`}>…
//
// `placeOf(id)` is where a node sits by its data; `at(id)` adds the drag in flight. `node` is
// the size every node is drawn at (edges and fit use it), `pad` the room fit leaves around them.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { clamp } from "../lib/format.js";

export function usePlane({ nodes, placeOf, node, pad, onMoved, onPick, onClear, ready = true, zoomMin = 0.25, zoomMax = 2.5 }) {
  const [view, setView] = useState({ x: 0, y: 0, zoom: 1 });
  // While a node is dragged: its id and the place it is at now (kept when let go).
  const [moving, setMoving] = useState(null);
  const planeRef = useRef(null);
  const drag = useRef(null);
  const live = useRef({});
  live.current = { view, placeOf, onMoved, onPick, onClear };
  const at = (id) => (moving && moving.id === id ? moving : placeOf(id));

  useEffect(() => {
    const el = planeRef.current;
    if (!el) return undefined;
    const wheel = (e) => {
      e.preventDefault();
      const { view: v } = live.current;
      const r = el.getBoundingClientRect();
      const px = e.clientX - r.left;
      const py = e.clientY - r.top;
      const zoom = clamp(v.zoom * Math.exp(-e.deltaY * 0.0015), zoomMin, zoomMax);
      setView({ zoom, x: px - ((px - v.x) * zoom) / v.zoom, y: py - ((py - v.y) * zoom) / v.zoom });
    };
    el.addEventListener("wheel", wheel, { passive: false });
    return () => el.removeEventListener("wheel", wheel);
  }, [ready]);

  const fit = () => {
    const el = planeRef.current;
    if (!el || nodes.length === 0) return;
    const xs = nodes.map((id) => at(id).x);
    const ys = nodes.map((id) => at(id).y);
    const minX = Math.min(...xs) - pad.x;
    const minY = Math.min(...ys) - pad.y;
    const w = Math.max(...xs) + node.w + pad.x - minX;
    const h = Math.max(...ys) + node.h + pad.y - minY;
    const zoom = clamp(Math.min(el.clientWidth / w, el.clientHeight / h), zoomMin, 1);
    setView({ zoom, x: (el.clientWidth - w * zoom) / 2 - minX * zoom, y: (el.clientHeight - h * zoom) / 2 - minY * zoom });
  };

  const down = (e, id = null) => {
    if (e.button !== 0) return;
    e.stopPropagation();
    e.currentTarget.setPointerCapture(e.pointerId);
    drag.current = { id, sx: e.clientX, sy: e.clientY, from: id ? at(id) : null, view: live.current.view, went: false };
  };
  const move = (e) => {
    const d = drag.current;
    if (!d) return;
    const dx = e.clientX - d.sx;
    const dy = e.clientY - d.sy;
    if (!d.went && Math.hypot(dx, dy) < 4) return;
    d.went = true;
    if (d.id) setMoving({ id: d.id, x: Math.round(d.from.x + dx / d.view.zoom), y: Math.round(d.from.y + dy / d.view.zoom) });
    else setView({ ...d.view, x: d.view.x + dx, y: d.view.y + dy });
  };
  const up = (e) => {
    const d = drag.current;
    drag.current = null;
    if (!d) return;
    if (d.id && d.went) {
      const x = Math.round(d.from.x + (e.clientX - d.sx) / d.view.zoom);
      const y = Math.round(d.from.y + (e.clientY - d.sy) / d.view.zoom);
      Promise.resolve(live.current.onMoved(d.id, x, y)).finally(() => setMoving(null));
      return;
    }
    if (d.id) live.current.onPick(d.id);
    else if (!d.went) live.current.onClear();
  };

  return {
    planeRef,
    view,
    moving,
    at,
    fit,
    planeProps: { onPointerDown: (e) => down(e), onPointerMove: move, onPointerUp: up, onPointerCancel: up },
    nodeDown: (e, id) => down(e, id),
  };
}

// A curve between two nodes of size `w` × `h`, as an SVG path and its middle point for the label:
// from the right middle of one to the left middle of the other when they sit side by side (or
// the reverse, when the second is to the left), and from the bottom middle to the top middle when
// one is under the other (another lane, the same column).
export function curve(a, b, w, h) {
  const across = Math.abs(b.x - a.x) >= w * 0.75;
  if (!across) {
    const down = b.y >= a.y;
    const x1 = a.x + w / 2;
    const x2 = b.x + w / 2;
    const y1 = down ? a.y + h : a.y;
    const y2 = down ? b.y : b.y + h;
    const dy = Math.max(30, Math.abs(y2 - y1) / 2) * (down ? 1 : -1);
    return { d: `M ${x1} ${y1} C ${x1} ${y1 + dy}, ${x2} ${y2 - dy}, ${x2} ${y2}`, mx: (x1 + x2) / 2, my: (y1 + y2) / 2 };
  }
  const forward = b.x >= a.x;
  const x1 = forward ? a.x + w : a.x;
  const x2 = forward ? b.x : b.x + w;
  const y1 = a.y + h / 2;
  const y2 = b.y + h / 2;
  const dx = Math.max(40, Math.abs(x2 - x1) / 2) * (forward ? 1 : -1);
  return { d: `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`, mx: (x1 + x2) / 2, my: (y1 + y2) / 2 };
}
