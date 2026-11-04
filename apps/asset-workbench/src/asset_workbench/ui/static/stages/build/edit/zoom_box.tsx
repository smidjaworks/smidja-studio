// The build pages' ZoomBox (../zoom_box.js, still plain JS) as edit's typed modules use it: the same
// component, its props said, the ones a caller leaves out passed as left out.

import type { ComponentChildren, JSX } from "preact";
import { ZoomBox as BuildZoomBox } from "../zoom_box.js";

type ZoomBoxProps = {
  zoom: number;
  onZoom: (factor: number) => void;
  keys?: boolean;
  className?: string;
  onPointerDown?: (event: PointerEvent) => void;
  children?: ComponentChildren;
};

export function ZoomBox({ onPointerDown, children, ...rest }: ZoomBoxProps): JSX.Element {
  return <BuildZoomBox onPointerDown={onPointerDown} {...rest}>{children}</BuildZoomBox>;
}
