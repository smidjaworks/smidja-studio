"use strict";

// Pack's "play" view: the packed sheet played as an animation, frame by frame through the
// atlas the save would write -- each frame cut from the sheet at its box and put back at its
// offset in its source frame, the way an engine reading the atlas would. A wrong order, a
// box off by a pixel or a trimmed frame that jumps shows here before anything is saved.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { IconPause, IconPlay, IconStepBack, IconStepForward } from "../../ui/icons.js";
import { usePlayer } from "./stage_hooks.js";

// The tallest the played frame is drawn; small frames are drawn a whole number of times larger.
const STAGE_HEIGHT = 240;

function frameSize(frames) {
  return [
    Math.max(1, ...frames.map((f) => f.source.w)),
    Math.max(1, ...frames.map((f) => f.source.h)),
  ];
}

// What the atlas says, checked against the sheet: every box inside it, and the frames in
// the order they were packed.
function check(layout) {
  const { sheet, frames } = layout;
  const inside = frames.filter((f) => f.x >= 0 && f.y >= 0 && f.x + f.w <= sheet.width && f.y + f.h <= sheet.height);
  const ordered = frames.every((f, i) => f.index === i);
  const trimmed = frames.filter((f) => f.w !== f.source.w || f.h !== f.source.h).length;
  return { inside: inside.length, ordered, trimmed, ok: inside.length === frames.length && ordered };
}

export function SheetPlayer({ src, layout, fps, pixelated }) {
  const canvas = useRef(null);
  const [image, setImage] = useState(null);
  const frames = layout.frames;
  const count = frames.length;
  const [w, h] = frameSize(frames);
  const rate = fps > 0 ? fps : 12;
  const { at, setAt, setPlaying, playing, step } = usePlayer(count, () => 1000 / rate);

  useEffect(() => {
    const img = new Image();
    img.onload = () => setImage(img);
    img.src = src;
  }, [src]);
  useEffect(() => { setAt((i) => (i < count ? i : 0)); }, [count]);

  // Draw the frame: cut from the sheet at its box, placed at its offset in its source frame.
  useEffect(() => {
    const el = canvas.current;
    const frame = frames[Math.min(at, count - 1)];
    if (!el || !image || !frame) return;
    const ctx = el.getContext("2d");
    ctx.imageSmoothingEnabled = !pixelated;
    ctx.clearRect(0, 0, w, h);
    // The preview may be the sheet scaled down to fit the page.
    const scale = image.naturalWidth / layout.sheet.width;
    ctx.drawImage(image, frame.x * scale, frame.y * scale, frame.w * scale, frame.h * scale,
      frame.source.offset_x, frame.source.offset_y, frame.w, frame.h);
  }, [image, at, frames, w, h, pixelated]);

  const zoom = Math.max(1, Math.floor(STAGE_HEIGHT / h));
  const frame = frames[Math.min(at, count - 1)];
  const verdict = check(layout);

  return html`<div class="sheet-play">
    <div class="sheet-mini" aria-label="the cell playing now, on the sheet">
      <img src=${src} alt="" />
      ${frame && html`<span class="sheet-now" style=${
        `left: ${(frame.x / layout.sheet.width) * 100}%; top: ${(frame.y / layout.sheet.height) * 100}%;` +
        ` width: ${(frame.w / layout.sheet.width) * 100}%; height: ${(frame.h / layout.sheet.height) * 100}%`}></span>`}
    </div>
    <div class="checker sheet-stage">
      <canvas ref=${canvas} width=${w} height=${h} aria-label=${`frame ${at + 1} of ${count}`}
        style=${`width: ${w * zoom}px; image-rendering: ${pixelated ? "pixelated" : "auto"}`}></canvas>
    </div>
    <div class="sheet-side">
      <div class="controls">
        <span class="anim-transport">
          <button type="button" class="icon-btn" aria-label="a frame back" title="a frame back" onClick=${() => step(-1)}><${IconStepBack} size="md" /></button>
          <button type="button" class="icon-btn anim-play" aria-label=${playing ? "pause" : "play"} title=${playing ? "pause" : "play"}
            onClick=${() => setPlaying((p) => !p)}>${playing ? html`<${IconPause} size="md" />` : html`<${IconPlay} size="md" />`}</button>
          <button type="button" class="icon-btn" aria-label="a frame on" title="a frame on" onClick=${() => step(1)}><${IconStepForward} size="md" /></button>
        </span>
      </div>
      <span class="stats"><span class="sheet-at">frame ${at + 1} / ${count}</span> · ${rate} fps</span>
      ${frame && html`<span class="stats">box ${frame.x},${frame.y} ${frame.w}×${frame.h}</span>`}
      <span class=${"sheet-check " + (verdict.ok ? "ok" : "bad")}>
        ${verdict.ok
          ? `${count} of ${count} frames found in the atlas, in packing order` +
            (verdict.trimmed ? `, ${verdict.trimmed} trimmed and put back at their offsets` : "")
          : `${verdict.inside} of ${count} boxes lie inside the sheet${verdict.ordered ? "" : "; the frames are out of order"}`}
      </span>
    </div>
  </div>`;
}
