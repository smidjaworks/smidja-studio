// The zoom chip over edit's canvas and its compare view: zoom out, the zoom in percent, zoom in.

import type { JSX, TargetedPointerEvent } from "preact";
import { IconMinus, IconPlus } from "../../ui/icons.js";
import { classes } from "../../lib/format.js";
import { t } from "../../lib/i18n.js";
import { knob } from "../../lib/knobs.js";
import { IconButton } from "../../ui/icon_button.js";
import "./stage_keys.js";

type ZoomBoxProps = {
  zoom: number;
  onZoom: (factor: number) => void;
  keys?: boolean;
  className?: string;
  onPointerDown?: (event: TargetedPointerEvent<HTMLSpanElement>) => void;
  children?: Children;
};

// `onZoom(factor)` scales by edit's zoom step, as its - and + keys do. `keys` names the edit page's - and + in the titles;
// `children` follow (fit, 1:1, the grid).
export function ZoomBox({ zoom, onZoom, keys = false, className = "", onPointerDown, children }: ZoomBoxProps): JSX.Element {
  const step = (): number => knob("edit", "zoom_step");
  return (
    <span class={classes("zoom-box", className)} onPointerDown={onPointerDown}>
      <IconButton icon={IconMinus} size="sm" look="zoom-step" label={t("zoom out")} hint={keys ? t("zoom out (-)") : undefined} onClick={() => onZoom(1 / step())} />
      <span class="zoom-label">{Math.round(zoom * 100)}%</span>
      <IconButton icon={IconPlus} size="sm" look="zoom-step" label={t("zoom in")} hint={keys ? t("zoom in (+)") : undefined} onClick={() => onZoom(step())} />
      {children}
    </span>
  );
}
