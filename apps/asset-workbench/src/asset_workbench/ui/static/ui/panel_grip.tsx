// A side panel's edge, dragged to set how wide the panel is (board list width canvas 2026-11-22,
// W3): a 6px zone over the panel's right edge with the col-resize cursor, a 2px --accent-info line
// on hover, on focus and while dragged, the width in a mono chip while dragged. A double-click
// gives the width back (`onReset`: the panel follows the screen again). Focused, ← and → change it
// by 16px. The panel is the grip's parent; the grip measures it for its value and its keys.
// The pointer is followed on the window (lib/pointer.ts), so the drag goes on off the edge.

import type { JSX, RefObject } from "preact";
import { useEffect, useLayoutEffect, useRef, useState } from "../vendor/hooks.module.js";
import { dragOnWindow } from "../lib/pointer.js";

const STEP = 16;

// The panel's width as it is drawn now.
const widthNow = (grip: HTMLElement | null): number => Math.round(grip?.parentElement?.getBoundingClientRect().width || 0);

const clamped = (value: number, min: number, max: number): number => Math.max(min, Math.min(max, Math.round(value)));

// How wide the grip's panel is now, told again whenever it changes; `asked` is a width asked for and
// not drawn yet (keys pressed fast come before the redraw), let go once the panel is redrawn.
function usePanelWidth(gripRef: RefObject<HTMLDivElement | null>, asked: { current: number | null }): number {
  const [width, setWidth] = useState(0);
  useLayoutEffect(() => {
    const panel = gripRef.current?.parentElement;
    if (!panel) return undefined;
    const tell = () => { asked.current = null; setWidth(widthNow(gripRef.current)); };
    tell();
    if (typeof ResizeObserver === "undefined") return undefined;
    const watch = new ResizeObserver(tell);
    watch.observe(panel);
    return () => watch.disconnect();
  }, []);
  return width;
}

type PanelGripProps = {
  min: number; max: number; label: string; title: string;
  onWidth: (width: number) => void; onReset: () => void;
};

/**
 * `min`, `max` the widths a drag or a key keeps to; `onWidth(width)` hears each new one,
 * `onReset()` a double-click. `label` names the edge for a screen reader, `title` is its tooltip.
 */
export function PanelGrip({ min, max, label, title, onWidth, onReset }: PanelGripProps): JSX.Element {
  const gripRef = useRef<HTMLDivElement | null>(null);
  const askedRef = useRef<number | null>(null);
  const width = usePanelWidth(gripRef, askedRef);
  const [isDragging, setDragging] = useState(false);
  const stopRef = useRef<(() => void) | null>(null);
  useEffect(() => () => stopRef.current?.(), []);
  const handleDown = (down: PointerEvent) => {
    if (down.button !== 0) return;
    down.preventDefault(); // no text selected on the way; the focus is taken by hand
    gripRef.current?.focus();
    const startX = down.clientX;
    const startWidth = widthNow(gripRef.current);
    askedRef.current = null;
    setDragging(true);
    stopRef.current = dragOnWindow((event) => onWidth(clamped(startWidth + event.clientX - startX, min, max)), () => setDragging(false));
  };
  const handleKey = (event: KeyboardEvent) => {
    const step = event.key === "ArrowRight" ? STEP : event.key === "ArrowLeft" ? -STEP : 0;
    if (!step) return;
    event.preventDefault();
    event.stopPropagation(); // the place's own keys never hear it
    askedRef.current = clamped((askedRef.current ?? widthNow(gripRef.current)) + step, min, max);
    onWidth(askedRef.current);
  };
  return <div ref={gripRef} class={"panel-grip" + (isDragging ? " dragging" : "")} role="separator" aria-orientation="vertical"
    tabIndex={0} aria-label={label} title={title} aria-valuenow={width} aria-valuemin={min} aria-valuemax={max}
    onPointerDown={handleDown} onDblClick={onReset} onKeyDown={handleKey}>
    {isDragging && <span class="panel-grip-chip">{`${width}px`}</span>}
  </div>;
}
