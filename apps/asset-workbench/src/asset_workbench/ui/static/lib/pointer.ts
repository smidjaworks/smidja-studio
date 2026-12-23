// A drag followed on the whole window rather than on the element it started on: a bar dragged
// to resize something keeps moving when the pointer runs off it, and ends wherever it is let go.
// Pointer capture does this for an element that stays put; this is for one that is re-drawn as
// it moves, or a drag started from a handler that has no element to capture on.

// `onMove(event)` on every move until the pointer is let go, then `onEnd(event)`. Answers a stop
// that ends the drag early (a component going away mid-drag).
export function dragOnWindow(onMove: (event: PointerEvent) => void, onEnd?: (event: PointerEvent) => void): () => void {
  const stop = (): void => {
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerup", handleUp);
  };
  const handleUp = (event: PointerEvent): void => {
    stop();
    if (onEnd) onEnd(event);
  };
  window.addEventListener("pointermove", onMove);
  window.addEventListener("pointerup", handleUp);
  return stop;
}

// A place in a picture, a plane or the window.
export type Point = { x: number; y: number };

// Whether the focus (or a drag) went out of `area`, by a focusout's or a dragleave's
// `relatedTarget`: moving between two of its own parts is not leaving it, going nowhere is.
export const hasLeft = (event: { relatedTarget: EventTarget | null }, area: Element | null | undefined): boolean =>
  !area?.contains(event.relatedTarget as Node | null);
