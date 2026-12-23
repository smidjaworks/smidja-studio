// A plane's view: where its origin sits on the screen and how far it is zoomed, as the board and
// the story's plane (shared/plane.js) keep it. `zoomAt` zooms about a point so what is under the
// pointer stays under it; `useWheelZoom` does that for the wheel over an element. Edit and
// compare zoom about their centre and keep their own arithmetic, stepping by `wheelStep`.

import { useEffect } from "../vendor/hooks.module.js";
import { clamp } from "./format.js";
import { useLatest } from "./hooks.js";

export type View = { x: number; y: number; zoom: number };
export type Size = { w: number; h: number };
type WheelZoomOptions = {
  view: View;
  onView: (view: View) => void;
  min: number;
  max: number;
};

// How fast the wheel zooms: a notch of about 100 is a seventh closer or further.
const WHEEL_RATE = 0.0015;

// Edit's and compare's zoom for a notch of the wheel: a quarter closer, or as much back.
const WHEEL_STEP = 1.25;
export const wheelStep = (event: WheelEvent): number => (event.deltaY < 0 ? WHEEL_STEP : 1 / WHEEL_STEP);

// `view` zoomed to `zoom`, about the point (`pointX`, `pointY`) in the element's own pixels.
export function zoomAt(view: View, pointX: number, pointY: number, zoom: number): View {
  return {
    zoom,
    x: pointX - ((pointX - view.x) * zoom) / view.zoom,
    y: pointY - ((pointY - view.y) * zoom) / view.zoom,
  };
}

// A point on screen as a point on the plane, whose element `rect` bounds.
export const pointIn = (view: View, rect: DOMRect, clientX: number, clientY: number): { x: number; y: number } =>
  ({ x: (clientX - rect.left - view.x) / view.zoom, y: (clientY - rect.top - view.y) / view.zoom });

// The wheel over the element `ref` holds zooms at the pointer, between `min` and `max`. It is a
// listener of its own (not onWheel) so it can stop the page scrolling. The newest view and
// `onView` are the ones used; `deps` say when to listen again (the element drawn anew).
export function useWheelZoom(ref: { current: HTMLElement | null }, options: WheelZoomOptions,
  deps: ReadonlyArray<unknown> = []): void {
  const latest = useLatest(options);
  useEffect(() => {
    const element = ref.current;
    if (!element) return undefined;
    const handleWheel = (event: WheelEvent): void => {
      event.preventDefault();
      const { view, onView, min, max } = latest.current;
      const box = element.getBoundingClientRect();
      const zoom = clamp(view.zoom * Math.exp(-event.deltaY * WHEEL_RATE), min, max);
      onView(zoomAt(view, event.clientX - box.left, event.clientY - box.top, zoom));
    };
    element.addEventListener("wheel", handleWheel, { passive: false });
    return () => element.removeEventListener("wheel", handleWheel);
  }, deps);
}
