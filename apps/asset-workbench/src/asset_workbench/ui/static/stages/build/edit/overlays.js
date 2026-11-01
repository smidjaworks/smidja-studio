"use strict";

// Pieces drawn over the canvas: the freehand loop's popover, the size guides and the transform box.

import { useLayoutEffect, useRef } from "../../../vendor/hooks.module.js";
import { html } from "../../../lib/html.js";
import { percent } from "../sizes.js";
import { Check } from "../../../ui/toggles.js";
import { Slider } from "../slider.js";

// The freehand loop waiting to be accepted: how finely the outline follows it, whether it is taken
// as its convex hull, and what it became.
export function LoopPopover({ count, corners, simplify, onSimplify, convex, onConvex, onAgain, onAccept }) {
  return html`<div class="lasso-pop" role="group" aria-label="freehand shape" onPointerDown=${(e) => e.stopPropagation()}>
    <span class="option-label">freehand</span>
    <${Slider} layout="option" label="simplify" min="0" max="100" value=${simplify}
      onInput=${(e) => onSimplify(Number(e.currentTarget.value))} />
    <${Check} label="make convex" checked=${convex} onChange=${(e) => onConvex(e.currentTarget.checked)} />
    <span class="lasso-count">${count} points → ${corners} corners</span>
    <div class="pair">
      <button type="button" class="btn tonal small" onClick=${onAgain}>draw again</button>
      <button type="button" class="btn filled small" disabled=${corners < 3} onClick=${onAccept}>accept</button>
    </div>
  </div>`;
}

// The lines drawn over the frame: the set's median height and the row the feet stand on, this
// frame's character box, and its height. The wrap is the frame, so a row is a top in px.
export function SizeGuides({ survey, index, zoom }) {
  const f = survey.frames[index];
  if (!f.height) return null;
  const feet = survey.line != null ? survey.line : Math.max(...survey.frames.filter((x) => x.height).map((x) => x.foot + 1));
  const medianTop = feet - survey.median;
  return html`<div class="size-guides">
    <div class="guide" style=${`top:${medianTop * zoom}px`}></div>
    <span class="size-chip guide-chip" style=${`top:${medianTop * zoom}px;right:6px`}>set median ${survey.median} px</span>
    <div class="guide foot" style=${`top:${feet * zoom}px`}></div>
    <span class="size-chip ok guide-chip" style=${`top:${feet * zoom + 12}px;left:6px`}>foot line · y ${feet}</span>
    <div class=${"guide-box" + (f.off ? " off" : "")}
         style=${`left:${f.left * zoom}px;top:${f.top * zoom}px;width:${f.width * zoom}px;height:${f.height * zoom}px`}></div>
    <span class=${"size-chip guide-chip" + (f.off ? " warn" : "")}
          style=${`left:${f.left * zoom}px;top:${f.top * zoom - 14}px`}>${f.height} px${f.off ? ` · ${percent(f.drift)}` : ""}</span>
  </div>`;
}

// The transform tool's box over the frame (canvas 2026-10-30, 11A): what a free turn turns, dashed,
// turned by `angle`, with the handle above it; `preview` is the frame as the turn would leave it
// (transforming.js previewOf), drawn where it lands. In the frame's pixels, placed by `zoom`.
export function TransformBox({ box, angle, zoom, preview }) {
  const ref = useRef(null);
  useLayoutEffect(() => {
    if (!preview || !ref.current) return;
    ref.current.getContext("2d").putImageData(new ImageData(preview.data, preview.width, preview.height), 0, 0);
  }, [preview]);
  const at = (x, y, w, h) => `left:${x * zoom}px;top:${y * zoom}px;width:${w * zoom}px;height:${h * zoom}px`;
  return html`${preview &&
    html`<canvas class="transform-preview" ref=${ref} width=${preview.width} height=${preview.height}
      style=${at(preview.dx, preview.dy, preview.width, preview.height)}></canvas>`}
    <div class="transform-box" style=${`${at(box.x, box.y, box.w, box.h)};transform:rotate(${angle}deg)`}>
      <span class="transform-corner tl"></span><span class="transform-corner tr"></span>
      <span class="transform-corner bl"></span><span class="transform-corner br"></span>
      <span class="transform-stem"></span><span class="transform-handle"></span>
    </div>`;
}
