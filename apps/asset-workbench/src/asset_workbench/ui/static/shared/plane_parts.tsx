// What a plane draws while it is worked, the board's parts shared with the catalog's relations map
// (TODO canvas 2026-11-20, R1 + R2): the relate dot on a thing's right edge, the dashed line drawn
// from it while it is dragged, and the box a drag draws round what it selects. Each is drawn in
// the plane's own units (inside its transformed layer); the dot keeps its size on screen.
//
//   <RelateDot at={{ x: w, y: h / 2 }} zoom={view.zoom} title={…} onDown={(e) => relateDown(e, id)} />
//   <GhostLine from={frame} to={pointer} />   (inside the plane's SVG)
//   {box && <DragBox frame={box} />}
//
// And what the story's map and a dialog's flow share besides: the arrow a line ends in, *tidy* and
// *fit*, the card a picked node opens beside itself, the plane's own style, and the first fit.
//
//   <defs><ArrowMarker id="story-arrow" /></defs>   (then marker-end="url(#story-arrow)")
//   <PlaneButtons onTidy={tidy} canTidy={…} onFit={plane.fit} />
//   <PlanePop name={…} place={at(id)} nodeWidth={NODE_W} onClose={…}>…</PlanePop>
//   useFitOnce(nodes.length > 0, plane.fit);

import type { JSX } from "preact";
import { useEffect, useRef } from "../vendor/hooks.module.js";
import { t } from "../lib/i18n.js";
import type { View } from "../lib/view.js";
import { IconButton } from "../ui/icon_button.js";
import { IconX } from "../ui/icons.js";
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

// The arrow at a line's end; `id` is what the line's `marker-end` names, one per plane's SVG.
export function ArrowMarker({ id }: { id: string }): JSX.Element {
  return (
    <marker id={id} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
      <path d="M0 0L10 5L0 10z" />
    </marker>
  );
}

type PlaneButtonsProps = { onTidy: () => void; canTidy: boolean; onFit: () => void };

// *tidy* (once something was placed by hand) and *fit*, at the end of a plane's bar.
export function PlaneButtons({ onTidy, canTidy, onFit }: PlaneButtonsProps): JSX.Element {
  return (
    <>
      <button type="button" class="btn tonal small" onClick={onTidy} disabled={!canTidy}>{t("tidy")}</button>
      <button type="button" class="btn tonal small" onClick={onFit}>{t("fit")}</button>
    </>
  );
}

// How far a node's card stands off its right edge.
const POP_GAP = 12;

type PlanePopProps = { name: string; place: Place; nodeWidth: number; facts?: Children; onClose: () => void; children: Children };

// The card of the node picked, beside it on the plane: its name, `facts` after it, and ×.
export function PlanePop({ name, place, nodeWidth, facts, onClose, children }: PlanePopProps): JSX.Element {
  return (
    <div class="story-pop" style={`left:${place.x + nodeWidth + POP_GAP}px;top:${place.y}px`} role="dialog" aria-label={name} onPointerDown={(e) => e.stopPropagation()}>
      <div class="story-pop-head"><b>{name}</b>{facts}<span class="grow"></span>
        <IconButton icon={IconX} size="sm" label={t("close")} onClick={onClose} /></div>
      {children}
    </div>
  );
}

// The style of a plane's layer, `width` × `height` in its own units, as `view` shows it.
export const planeStyle = (view: View, width: number, height: number): string =>
  `transform:translate(${view.x}px, ${view.y}px) scale(${view.zoom});width:${width}px;height:${height}px`;

// Everything shown once, when there is first something to show; after that the view is the person's.
export function useFitOnce(isReady: boolean, fit: () => void): void {
  const isFitted = useRef(false);
  useEffect(() => { if (isReady && !isFitted.current) { isFitted.current = true; fit(); } }, [isReady]);
}
