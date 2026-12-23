// The zoom chip over edit's canvas and its compare view: zoom out, the zoom in percent, zoom in.

import type { JSX, TargetedPointerEvent } from "preact";
import { IconMinus, IconPlus } from "../../ui/icons.js";
import { classes } from "../../lib/format.js";
import { t } from "../../lib/i18n.js";
import { IconButton } from "../../ui/icon_button.js";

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
    <span class={classes("zoom-box", className)} onPointerDown={onPointerDown}>
      <IconButton icon={IconMinus} size="sm" look="zoom-step" label={t("zoom out")} hint={keys ? t("zoom out (-)") : undefined} onClick={() => onZoom(1 / 1.5)} />
      <span class="zoom-label">{Math.round(zoom * 100)}%</span>
      <IconButton icon={IconPlus} size="sm" look="zoom-step" label={t("zoom in")} hint={keys ? t("zoom in (+)") : undefined} onClick={() => onZoom(1.5)} />
      {children}
    </span>
  );
}
