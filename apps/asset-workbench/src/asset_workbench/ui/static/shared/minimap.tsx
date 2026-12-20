// A whole plane small, in its corner (the board's, and the catalog's relations map; TODO canvas
// 2026-11-20, R2): what is where, and the part shown; a press moves there, a drag follows the
// pointer. Each frame is drawn as `.bd-mini-<kind>` (a board's group, note, ink; a map's card).

import type { JSX, TargetedPointerEvent } from "preact";
import type { ElementSize } from "../lib/hooks.js";
import type { View } from "../lib/view.js";
import type { Frame } from "./plane_geometry.js";

const WIDTH = 180;
const HEIGHT = 110;

export type MiniFrame = Frame & { id: string; kind: string };

type MinimapProps = { frames: ReadonlyArray<MiniFrame>; view: View; size: ElementSize; label: string; onView: (view: View) => void };

// The plane's extent and what is shown, and the scale that fits them in the minimap.
function measure(frames: ReadonlyArray<MiniFrame>, view: View, size: ElementSize) {
  const shown: Frame = { x: -view.x / view.zoom, y: -view.y / view.zoom, w: size.width / view.zoom, h: size.height / view.zoom };
  const xs = frames.flatMap((i) => [i.x, i.x + i.w]).concat([shown.x, shown.x + shown.w]);
  const ys = frames.flatMap((i) => [i.y, i.y + i.h]).concat([shown.y, shown.y + shown.h]);
  const x0 = Math.min(...xs);
  const y0 = Math.min(...ys);
  const scale = Math.min(WIDTH / (Math.max(...xs) - x0 || 1), HEIGHT / (Math.max(...ys) - y0 || 1));
  return { shown, x0, y0, scale };
}

export function Minimap({ frames, view, size, label, onView }: MinimapProps): JSX.Element | null {
  if (!frames.length || !size.width) return null;
  const { shown, x0, y0, scale } = measure(frames, view, size);
  const at = (frame: Frame) => `left:${(frame.x - x0) * scale}px;top:${(frame.y - y0) * scale}px;width:${Math.max(2, frame.w * scale)}px;height:${Math.max(2, frame.h * scale)}px`;
  const go = (e: TargetedPointerEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const bx = (e.clientX - rect.left) / scale + x0;
    const by = (e.clientY - rect.top) / scale + y0;
    onView({ ...view, x: size.width / 2 - bx * view.zoom, y: size.height / 2 - by * view.zoom });
  };
  return (
    <div class="bd-minimap" style={`width:${WIDTH}px;height:${HEIGHT}px`} role="img" aria-label={label}
      onPointerDown={(e) => { e.stopPropagation(); e.currentTarget.setPointerCapture(e.pointerId); go(e); }}
      onPointerMove={(e) => { if (e.buttons & 1) go(e); }}>
      {frames.map((frame) => <span key={frame.id} class={"bd-mini-" + frame.kind} style={at(frame)}></span>)}
      <span class="bd-mini-view" style={at(shown)}></span>
    </div>
  );
}
