// Pieces drawn over the canvas: the freehand loop's popover, the size guides and the transform box.

import type { JSX } from "preact";
import { useLayoutEffect, useRef } from "../../../vendor/hooks.module.js";
import { percent } from "../sizes.js";
import { Check, checkedOf } from "../../../ui/toggles.js";
import { Slider } from "../../../ui/slider.js";
import { numberOf } from "./inputs.js";
import { isMeasured } from "./anchors.js";
import type { Survey } from "./live.js";
import type { TurnPreview } from "./transforming.js";
import type { Rect } from "./model/types.js";
import { t } from "../../../lib/i18n.js";

type LoopPopoverProps = {
  count: number;
  corners: number;
  simplify: number;
  onSimplify: (simplify: number) => void;
  convex: boolean;
  onConvex: (convex: boolean) => void;
  onAgain: () => void;
  onAccept: () => void;
};

// The freehand loop waiting to be accepted: how finely the outline follows it, whether it is taken
// as its convex hull, and what it became.
export function LoopPopover({ count, corners, simplify, onSimplify, convex, onConvex, onAgain, onAccept }: LoopPopoverProps): JSX.Element {
  return (
    <div class="lasso-pop" role="group" aria-label={t("freehand shape")} onPointerDown={(e) => e.stopPropagation()}>
      <span class="option-label">{t("freehand")}</span>
      <Slider layout="option" label={t("simplify")} min="0" max="100" value={simplify}
        onInput={(e) => onSimplify(numberOf(e))} />
      <Check label={t("make convex")} checked={convex} onChange={(e) => onConvex(checkedOf(e))} />
      <span class="lasso-count">{t("{n} points → {corners} corners", { n: count, corners })}</span>
      <div class="pair">
        <button type="button" class="btn tonal small" onClick={onAgain}>{t("draw again")}</button>
        <button type="button" class="btn filled small" disabled={corners < 3} onClick={onAccept}>{t("accept")}</button>
      </div>
    </div>
  );
}

type SizeGuidesProps = { survey: Survey; index: number; zoom: number };

// The lines drawn over the frame: the set's median height and the row the feet stand on, this
// frame's character box, and its height. The wrap is the frame, so a row is a top in px.
export function SizeGuides({ survey, index, zoom }: SizeGuidesProps): JSX.Element | null {
  const f = survey.frames[index];
  if (!isMeasured(f)) return null;
  const feet = survey.line != null ? survey.line : Math.max(...survey.frames.filter((x) => x.height).map((x) => x.foot! + 1)); // a frame with a height has its foot
  const medianTop = feet - survey.median;
  return (
    <div class="size-guides">
      <div class="guide" style={`top:${medianTop * zoom}px`}></div>
      <span class="size-chip guide-chip" style={`top:${medianTop * zoom}px;right:6px`}>{t("set median {n} px", { n: survey.median })}</span>
      <div class="guide foot" style={`top:${feet * zoom}px`}></div>
      <span class="size-chip ok guide-chip" style={`top:${feet * zoom + 12}px;left:6px`}>{t("foot line · y {y}", { y: feet })}</span>
      <div class={"guide-box" + (survey.frames[index].off ? " off" : "")}
        style={`left:${f.left * zoom}px;top:${f.top * zoom}px;width:${f.width * zoom}px;height:${f.height * zoom}px`}></div>
      <span class={"size-chip guide-chip" + (survey.frames[index].off ? " warn" : "")}
        style={`left:${f.left * zoom}px;top:${f.top * zoom - 14}px`}>{f.height} px{survey.frames[index].off ? ` · ${percent(survey.frames[index].drift)}` : ""}</span>
    </div>
  );
}

type TransformBoxProps = { box: Rect; angle: number; zoom: number; preview: TurnPreview | null };

// The transform tool's box over the frame (canvas 2026-10-30, 11A): what a free turn turns, dashed,
// turned by `angle`, with the handle above it; `preview` is the frame as the turn would leave it
// (transforming.ts previewOf), drawn where it lands. In the frame's pixels, placed by `zoom`.
export function TransformBox({ box, angle, zoom, preview }: TransformBoxProps): JSX.Element {
  const ref = useRef<HTMLCanvasElement | null>(null);
  useLayoutEffect(() => {
    if (!preview || !ref.current) return;
    ref.current.getContext("2d")!.putImageData(new ImageData(preview.data, preview.width, preview.height), 0, 0); // a canvas always gives a 2d context
  }, [preview]);
  const at = (x: number, y: number, w: number, h: number) => `left:${x * zoom}px;top:${y * zoom}px;width:${w * zoom}px;height:${h * zoom}px`;
  return (
    <>
      {preview &&
        <canvas class="transform-preview" ref={ref} width={preview.width} height={preview.height}
          style={at(preview.dx, preview.dy, preview.width, preview.height)}></canvas>}
      <div class="transform-box" style={`${at(box.x, box.y, box.w, box.h)};transform:rotate(${angle}deg)`}>
        <span class="transform-corner tl"></span><span class="transform-corner tr"></span>
        <span class="transform-corner bl"></span><span class="transform-corner br"></span>
        <span class="transform-stem"></span><span class="transform-handle"></span>
      </div>
    </>
  );
}
