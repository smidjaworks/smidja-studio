// Zoom and pan of the canvas: fit the frame, zoom about a point (whole steps from 1x up, so every
// pixel is the same size on screen) and the real size. A half-made anchor shape is dropped when the
// tool, the mark or the frame changes.

import { useEffect } from "../../../vendor/hooks.module.js";
import type { RefObject } from "preact";
import { clamp } from "../../../lib/format.js";
import type { EditSettings } from "./settings.js";
import type { Live } from "./live.js";
import type { Sides } from "./model/canvas.js";
import type { Point, Size } from "./model/types.js";

export const MIN_ZOOM = 0.25;
export const MAX_ZOOM = 32;
// The room left round a frame fitted to the view, both sides together.
export const FIT_MARGIN = 40;

type ViewEnv = {
  active: number;
  live: Live;
  setCorners: StateSetter<number[][] | null>;
  setLasso: StateSetter<number[][] | null>;
  setLoop: StateSetter<number[][] | null>;
  setPan: StateSetter<Point>;
  setRubber: StateSetter<number[] | null>;
  setZoom: StateSetter<number>;
  settings: EditSettings;
  viewport: RefObject<HTMLDivElement | null>;
};

export type View = {
  fit: (frame: Size | null | undefined) => void;
  zoomBy: (factor: number, centre?: Point | null) => void;
  actualSize: (frame: Size | null | undefined) => void;
  // The frame with `sides` round it brought into view, when some of it is out.
  reveal: (frame: Size | null | undefined, sides: Sides) => void;
};

// The zoom that shows the whole frame with a margin: whole from 1x up.
function fitZoom(view: HTMLElement, frame: Size): number {
  const zoom = Math.min(MAX_ZOOM, (view.clientWidth - FIT_MARGIN) / frame.width, (view.clientHeight - FIT_MARGIN) / frame.height);
  return zoom >= 1 ? Math.floor(zoom) : Math.max(MIN_ZOOM, zoom);
}

// From 1x up, whole zooms only, so every pixel is the same size on screen; always a step.
function steppedZoom(was: number, factor: number): number {
  let zoom = was * factor;
  if (zoom >= 1) zoom = factor > 1 ? Math.max(Math.round(zoom), Math.floor(was) + 1) : Math.min(Math.round(zoom), Math.ceil(was) - 1);
  return clamp(zoom, MIN_ZOOM, MAX_ZOOM);
}

const centred = (view: HTMLElement, frame: Size, zoom: number): Point => ({
  x: Math.round((view.clientWidth - frame.width * zoom) / 2),
  y: Math.round((view.clientHeight - frame.height * zoom) / 2),
});

export function useView(env: ViewEnv): View {
  const { active, live, setCorners, setLasso, setLoop, setPan, setRubber, setZoom, settings, viewport } = env;

  function fit(frame: Size | null | undefined): void {
    const view = viewport.current;
    if (!view || !frame) return;
    const zoom = fitZoom(view, frame);
    setZoom(zoom);
    setPan(centred(view, frame, zoom));
  }

  function zoomBy(factor: number, centre?: Point | null): void {
    const { zoom: was, pan: panWas } = live.current;
    const view = viewport.current;
    if (!view) return; // compare or the saved size is showing, with no canvas to zoom
    const at = centre || { x: view.clientWidth / 2, y: view.clientHeight / 2 };
    const zoom = steppedZoom(was, factor);
    setPan({ x: at.x - ((at.x - panWas.x) * zoom) / was, y: at.y - ((at.y - panWas.y) * zoom) / was });
    setZoom(zoom);
  }

  // The frame at one screen pixel to a pixel, in the middle: its real size.
  function actualSize(frame: Size | null | undefined): void {
    const view = viewport.current;
    if (!view || !frame) return;
    setZoom(1);
    setPan(centred(view, frame, 1));
  }

  function reveal(frame: Size | null | undefined, sides: Sides): void {
    const element = viewport.current;
    if (!element || !frame) return;
    const [left, top] = [Math.max(0, sides.left), Math.max(0, sides.top)];
    const whole = { width: frame.width + left + Math.max(0, sides.right), height: frame.height + top + Math.max(0, sides.bottom) };
    const { zoom: was, pan } = live.current;
    const [x, y] = [pan.x - left * was, pan.y - top * was];
    if (x >= 0 && y >= 0 && x + whole.width * was <= element.clientWidth && y + whole.height * was <= element.clientHeight) return;
    const zoom = Math.min(was, fitZoom(element, whole));
    const at = centred(element, whole, zoom);
    setZoom(zoom);
    setPan({ x: at.x + left * zoom, y: at.y + top * zoom });
  }

  useEffect(() => {
    setCorners(null);
    setRubber(null);
    setLasso(null);
    setLoop(null);
  }, [settings.tool, settings.anchors.place, settings.anchors.shape, active]);

  return { fit, zoomBy, actualSize, reveal };
}
