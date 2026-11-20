// What a plane draws while it is worked, the board's parts shared with the catalog's relations map
// (TODO canvas 2026-11-20, R1 + R2): the relate dot on a thing's right edge, the dashed line drawn
// from it while it is dragged, and the box a drag draws round what it selects. Each is drawn in
// the plane's own units (inside its transformed layer); the dot keeps its size on screen.
//
//   <RelateDot at={{ x: w, y: h / 2 }} zoom={view.zoom} title={…} onDown={(e) => relateDown(e, id)} />
//   <GhostLine from={frame} to={pointer} />   (inside the plane's SVG)
//   {box && <DragBox frame={box} />}

import type { JSX } from "preact";
import type { Frame, Place } from "./plane_geometry.js";

type RelateDotProps = { at: Place; zoom: number; title: string; onDown: (event: PointerEvent) => void };

// The dot a relation is dragged from (`.bd-relate`).
export function RelateDot({ at, zoom, title, onDown }: RelateDotProps): JSX.Element {
  return <span class="bd-relate" style={`left:${at.x}px;top:${at.y}px;--z:${1 / zoom}`} title={title} onPointerDown={onDown}></span>;
}

// The line from `from`'s right edge to the pointer while a relation is drawn (`.bd-ghost`), in an SVG.
export function GhostLine({ from, to }: { from: Frame; to: Place }): JSX.Element {
  return <line class="bd-ghost" x1={from.x + from.w} y1={from.y + from.h / 2} x2={to.x} y2={to.y} />;
}

// The box a drag on the plane draws round what it selects (`.bd-box`).
export function DragBox({ frame }: { frame: Frame }): JSX.Element {
  return <div class="bd-box" style={`left:${frame.x}px;top:${frame.y}px;width:${frame.w}px;height:${frame.h}px`}></div>;
}
