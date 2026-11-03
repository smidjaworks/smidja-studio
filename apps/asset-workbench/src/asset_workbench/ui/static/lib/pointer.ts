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
