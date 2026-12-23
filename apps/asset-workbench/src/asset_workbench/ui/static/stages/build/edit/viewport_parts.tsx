// What the two middles of the edit page share, by hand (viewport.tsx) and with AI
// (redraw/centre.tsx): the viewport's pointer, the box the frame lies in at the zoom, the pixel grid.

import type { ComponentChildren, JSX } from "preact";
import { leaveFilmstrip } from "./filmstrip.js";
import type { Editor } from "./editor.js";
import type { Frame } from "./model/types.js";

// From this zoom a pixel is big enough for the grid between pixels to be worth drawing.
export const GRID_ZOOM = 8;

// A press takes the keys back from the filmstrip; a middle press never scrolls the page, and a
// right click is the page's own menu or none.
export function viewportHandlers(e: Editor) {
  const { pointer } = e.work;
  return {
    onPointerDown: (event: PointerEvent) => { e.film.stop(); leaveFilmstrip(); pointer.onPointerDown(event); },
    onMouseDown: (event: MouseEvent) => { if (event.button === 1) event.preventDefault(); },
    onPointerMove: pointer.onPointerMove, onPointerUp: pointer.onPointerUp, onPointerCancel: pointer.onPointerUp,
    onLostPointerCapture: pointer.onPointerUp, onWheel: pointer.onWheel,
    onContextMenu: (event: Event) => event.preventDefault(),
  };
}

type FrameWrapProps = { editor: Editor; frame: Frame; className?: string; children?: ComponentChildren };

export function FrameWrap({ editor: e, frame, className = "", children }: FrameWrapProps): JSX.Element {
  const { zoom, pan } = e;
  return (
    <div class={"frame-wrap" + className} style={`left:${pan.x}px;top:${pan.y}px;width:${frame.width * zoom}px;height:${frame.height * zoom}px`}>
      {children}
    </div>
  );
}

export function PixelGrid({ editor: e }: { editor: Editor }): JSX.Element | null {
  if (!e.settings.pixelGrid || e.zoom < GRID_ZOOM) return null;
  return <div class="pixel-grid" style={`background-size:${e.zoom}px ${e.zoom}px`}></div>;
}
