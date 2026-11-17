// Pack's "play" view: the packed sheet played as an animation, frame by frame through the
// atlas the save would write -- each frame cut from the sheet at its box and put back at its
// offset in its source frame, the way an engine reading the atlas would. A wrong order, a
// box off by a pixel or a trimmed frame that jumps shows here before anything is saved.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../../vendor/hooks.module.js";
import { Transport } from "../../../shared/anim_play.js";
import { usePlayer } from "../../../lib/player.js";
import { boxStyle } from "./pack_model.js";
import type { Layout, LayoutFrame } from "./pack_model.js";
import { usePref } from "../../../lib/prefs.js";
import { Segmented } from "../../../ui/toggles.js";
import { VIEW_ZOOMS, viewScale } from "../../../shared/anim_clock.js";
import type { Zoom } from "../../../shared/anim_clock.js";
import { t } from "../../../lib/i18n.js";

// The room *fit* draws the played frame in; small frames are drawn a whole number of times larger.
const STAGE_HEIGHT = 240;
const STAGE_WIDTH = 480;

function frameSize(frames: LayoutFrame[]): [number, number] {
  return [
    Math.max(1, ...frames.map((f) => f.source.w)),
    Math.max(1, ...frames.map((f) => f.source.h)),
  ];
}

// What the atlas says, checked against the sheet: every box inside it, and the frames in
// the order they were packed.
function check({ sheet, frames }: Layout) {
  const inside = frames.filter((f) => f.x >= 0 && f.y >= 0 && f.x + f.w <= sheet.width && f.y + f.h <= sheet.height);
  const ordered = frames.every((f, i) => f.index === i);
  const trimmed = frames.filter((f) => f.w !== f.source.w || f.h !== f.source.h).length;
  return { inside: inside.length, ordered, trimmed, ok: inside.length === frames.length && ordered };
}

// The sheet loaded as an image, and the frame `at` drawn from it on the canvas: cut from the
// sheet at its box, placed at its offset in its source frame.
function useFrameCanvas(src: string, layout: Layout, at: number, pixelated: boolean) {
  const canvas = useRef<HTMLCanvasElement | null>(null);
  const [image, setImage] = useState<HTMLImageElement | null>(null);
  const frames = layout.frames;
  const [w, h] = frameSize(frames);
  useEffect(() => {
    const img = new Image();
    img.onload = () => setImage(img);
    img.src = src;
  }, [src]);
  useEffect(() => {
    const el = canvas.current;
    const frame = frames[Math.min(at, frames.length - 1)];
    const ctx = el && el.getContext("2d");
    if (!ctx || !image || !frame) return;
    ctx.imageSmoothingEnabled = !pixelated;
    ctx.clearRect(0, 0, w, h);
    // The preview may be the sheet scaled down to fit the page.
    const scale = image.naturalWidth / layout.sheet.width;
    ctx.drawImage(image, frame.x * scale, frame.y * scale, frame.w * scale, frame.h * scale,
      frame.source.offset_x, frame.source.offset_y, frame.w, frame.h);
  }, [image, at, frames, w, h, pixelated]);
  return { canvas, w, h };
}

type SheetPlayerProps = { src: string; layout: Layout; fps: number; pixelated: boolean };

export function SheetPlayer({ src, layout, fps, pixelated }: SheetPlayerProps): JSX.Element {
  const frames = layout.frames;
  const count = frames.length;
  const rate = fps > 0 ? fps : 12;
  const { at, setAt, setPlaying, playing, step } = usePlayer(count, () => 1000 / rate);
  const { canvas, w, h } = useFrameCanvas(src, layout, at, pixelated);
  useEffect(() => { setAt((i) => (i < count ? i : 0)); }, [count]);

  const [chosen, setChosen] = usePref<Zoom>("pack.play.zoom", "fit", { valid: (value) => VIEW_ZOOMS.includes(value as Zoom) });
  const zoom = viewScale(chosen, [w, h], STAGE_WIDTH, STAGE_HEIGHT);
  const frame = frames[Math.min(at, count - 1)];
  const verdict = check(layout);

  return (
    <div class="sheet-play">
      <div class="sheet-mini" aria-label={t("the cell playing now, on the sheet")}>
        <img src={src} alt="" />
        {frame && <span class="sheet-now" style={boxStyle(frame, layout.sheet)}></span>}
      </div>
      <div class="checker sheet-stage">
        <canvas ref={canvas} width={w} height={h} aria-label={t("frame {n} of {count}", { n: at + 1, count })}
          style={`width: ${w * zoom}px; image-rendering: ${pixelated ? "pixelated" : "auto"}`}></canvas>
      </div>
      <div class="sheet-side">
        <div class="controls">
          <Transport playing={playing} onToggle={() => setPlaying((p) => !p)} onStep={step} disabled={count < 1}>
            <span class="sheet-at">{t("frame {n} / {count}", { n: at + 1, count })}</span></Transport>
          <Segmented label={t("zoom")} value={chosen} onChange={setChosen}
            options={VIEW_ZOOMS.map((option) => ({ value: option, label: option === "fit" ? t("fit") : `${option}×` }))} />
        </div>
        <span class="stats">{t("{rate} fps", { rate })}</span>
        {frame && <span class="stats">{t("box {x},{y} {w}×{h}", { x: frame.x, y: frame.y, w: frame.w, h: frame.h })}</span>}
        <span class={"sheet-check " + (verdict.ok ? "ok" : "bad")}>
          {verdict.ok
            ? t("{count} of {count} frames found in the atlas, in packing order", { count }) +
              (verdict.trimmed ? t(", {n} trimmed and put back at their offsets", { n: verdict.trimmed }) : "")
            : t("{inside} of {count} boxes lie inside the sheet", { inside: verdict.inside, count }) +
              (verdict.ordered ? "" : t("; the frames are out of order"))}
        </span>
      </div>
    </div>
  );
}
