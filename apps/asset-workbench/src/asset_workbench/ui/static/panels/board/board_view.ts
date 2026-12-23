// Where the board place (board.tsx) looks at its board from: the view (remembered per board, a
// moment after it stops moving), the holder's size, and the moves of the view: fit, frame some
// things, zoom about the middle, bring a thing into the middle or just into view.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { clamp } from "../../lib/format.js";
import { pref, setPref } from "../../lib/prefs.js";
import { useElementSize } from "../../lib/hooks.js";
import type { ElementSize } from "../../lib/hooks.js";
import type { View } from "../../lib/view.js";
import { bounds } from "./model.js";
import type { BoardItem, Frame, Point } from "./model.js";
import { ZOOM_MAX, ZOOM_MIN } from "./canvas.js";

// The first board's view is `board.view`, as it was before there were several; another's `board.view.<id>`.
const viewPref = (id: string): string => (id === "1" ? "board.view" : `board.view.${id}`);

const clampZoom = (zoom: number): number => clamp(zoom, ZOOM_MIN, ZOOM_MAX);

// The view that shows `frame` in the middle of `size`, `margin` round it, at most at `most`.
function viewOn(frame: Frame, size: ElementSize, margin: number, most: number): View {
  const zoom = clampZoom(Math.min((size.width - margin) / frame.w, (size.height - margin) / frame.h, most));
  return { zoom, x: (size.width - frame.w * zoom) / 2 - frame.x * zoom, y: (size.height - frame.h * zoom) / 2 - frame.y * zoom };
}

// The holder's size, followed as it changes; observed again once the board is drawn (`isReady`).
function useHolderSize(isReady: boolean) {
  const holderRef = useRef<HTMLDivElement | null>(null);
  const size = useElementSize(holderRef, [isReady]);
  return { holderRef, size };
}

// How far `from`..`to` on screen has to move to lie within `first`..`last`; its start wins when it is longer.
const shiftInto = (from: number, to: number, first: number, last: number): number =>
  (from < first ? first - from : to > last ? Math.max(last - to, first - from) : 0);

// The view moved just enough to show the whole thing, clear of the holder's sides, of the dock at
// its foot and of the selection's bar at its head: a thing put on comes selected, and its own bar
// (style.css, .bd-bar: 12 px down, a row of small buttons high) must not cover it.
function revealing(was: View, size: ElementSize, item: Frame): View {
  const side = 24;
  const foot = 96;
  const head = 68;
  const left = was.x + item.x * was.zoom;
  const top = was.y + item.y * was.zoom;
  const dx = shiftInto(left, left + item.w * was.zoom, side, size.width - side);
  const dy = shiftInto(top, top + item.h * was.zoom, head, size.height - foot);
  return dx || dy ? { ...was, x: was.x + dx, y: was.y + dy } : was;
}

export function useBoardView(boardId: string, isReady: boolean) {
  const [view, setView] = useState<View>(() => pref(viewPref(boardId), { x: 80, y: 60, zoom: 1 },
    (value) => !!value && typeof (value as { zoom?: unknown }).zoom === "number")); // a stored pref is checked before it is used
  const { holderRef, size } = useHolderSize(isReady);
  // Where the board is looked at from, kept a moment after it stops moving.
  useEffect(() => {
    const timer = setTimeout(() => setPref(viewPref(boardId), view), 600);
    return () => clearTimeout(timer);
  }, [view]);
  const centreOfView = (): Point => ({ x: (size.width / 2 - view.x) / view.zoom, y: (size.height / 2 - view.y) / view.zoom });
  // All the board in view, at most at 150%.
  const fit = (items: ReadonlyArray<BoardItem>) => {
    const frame = bounds(items);
    if (frame && size.width) setView(viewOn(frame, size, 80, 1.5));
  };
  // The view fitted to these things, at most at full size.
  const frameThings = (things: ReadonlyArray<BoardItem>) => {
    const frame = bounds(things);
    if (frame && size.width) setView(viewOn(frame, size, 160, 1));
  };
  const zoomBy = (factor: number) => setView((was) => {
    const zoom = clampZoom(was.zoom * factor);
    return { zoom, x: size.width / 2 - ((size.width / 2 - was.x) * zoom) / was.zoom, y: size.height / 2 - ((size.height / 2 - was.y) * zoom) / was.zoom };
  });
  // The thing in the middle of the view, at the same zoom.
  const centreOn = (item: Frame) =>
    setView((was) => ({ ...was, x: size.width / 2 - (item.x + item.w / 2) * was.zoom, y: size.height / 2 - (item.y + item.h / 2) * was.zoom }));
  // The thing brought wholly into view, the view moved no more than that takes.
  const reveal = (item: Frame) => setView((was) => (size.width ? revealing(was, size, item) : was));
  // Whether the thing is off screen.
  const isAway = (item: Frame): boolean => {
    const left = view.x + item.x * view.zoom;
    const top = view.y + item.y * view.zoom;
    return left > size.width || top > size.height || left + item.w * view.zoom < 0 || top + item.h * view.zoom < 0;
  };
  // A thing's sheet rising from the board's foot: the thing kept in sight above it (`room` the
  // height left over the sheet).
  const keepAbove = (item: Frame, room: number) => setView((was) => {
    const foot = was.y + (item.y + item.h) * was.zoom;
    return foot > room ? { ...was, y: was.y - (foot - room) } : was;
  });
  // A board point from a point on screen.
  const pointAt = (clientX: number, clientY: number): Point => {
    const rect = (holderRef.current as HTMLDivElement).getBoundingClientRect(); // a drop lands on the holder, so it is there
    return { x: (clientX - rect.left - view.x) / view.zoom, y: (clientY - rect.top - view.y) / view.zoom };
  };
  return { view, setView, size, holderRef, centreOfView, fit, frameThings, zoomBy, centreOn, reveal, isAway, keepAbove, pointAt };
}

export type ViewState = ReturnType<typeof useBoardView>;
