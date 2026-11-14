// The zoom chip over edit's canvas and its compare view: zoom out, the zoom in percent, zoom in.

import type { JSX, TargetedPointerEvent } from "preact";
import { IconMinus, IconPlus } from "../../ui/icons.js";
import { t } from "../../lib/i18n.js";

type ZoomBoxProps = {
  zoom: number;
  onZoom: (factor: number) => void;
  keys?: boolean;
  className?: string;
  onPointerDown?: (event: TargetedPointerEvent<HTMLSpanElement>) => void;
  children?: Children;
};

// `onZoom(factor)` scales by 1.5 either way. `keys` names the edit page's - and + in the titles;
// `children` follow (fit, 1:1, the grid).
export function ZoomBox({ zoom, onZoom, keys = false, className = "", onPointerDown, children }: ZoomBoxProps): JSX.Element {
  return (
    <span class={"zoom-box" + (className ? " " + className : "")} onPointerDown={onPointerDown}>
      <button type="button" class="zoom-step" title={keys ? t("zoom out (-)") : t("zoom out")} aria-label={t("zoom out")} onClick={() => onZoom(1 / 1.5)}><IconMinus size="sm" /></button>
      <span class="zoom-label">{Math.round(zoom * 100)}%</span>
      <button type="button" class="zoom-step" title={keys ? t("zoom in (+)") : t("zoom in")} aria-label={t("zoom in")} onClick={() => onZoom(1.5)}><IconPlus size="sm" /></button>
      {children}
    </span>
  );
}
