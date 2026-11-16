// The clip's canvas on make moves' first step (moves_picture.tsx; TODO canvas 2026-11-16, P2): the
// picture read at its own size, the canvas drawn with the picture where the anchor puts it, and
// the fields that set it (moves_canvas.ts works it out).

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { NumberField } from "../../ui/fields.js";
import { Segmented } from "../../ui/toggles.js";
import { AnchorGrid } from "../../ui/anchor_grid.js";
import { HelpTip } from "../../ui/help_tip.js";
import * as api from "../../lib/api.js";
import { t, tw } from "../../lib/i18n.js";
import { ANCHOR_CELLS, FILLS, MOST_SIDE, PRESETS, anchorWords, canvasSize, placeOf } from "./moves_canvas.js";
import type { CanvasAnchor, CanvasFill, CanvasPreset, ClipCanvas, Size } from "./moves_canvas.js";
import type { MovesSource } from "./moves_model.js";
import type { Moves } from "./moves.js";

// The picture every move starts from, whole: its address, its size once read, and its top-left
// colour (what the corner fill is).
export type ClipPicture = { src: string; size: Size | null; corner: string | null };

const fullUrl = (source: MovesSource): string =>
  source.render ? api.generate.imageUrl(source.render) : source.library ? api.library.imageUrl(source.library) : source.thumb;

// The top-left pixel of a loaded picture, as a CSS colour.
function cornerOf(image: HTMLImageElement): string | null {
  const canvas = document.createElement("canvas");
  canvas.width = 1;
  canvas.height = 1;
  const context = canvas.getContext("2d");
  if (!context) return null;
  context.drawImage(image, 0, 0, 1, 1, 0, 0, 1, 1);
  const [red, green, blue] = context.getImageData(0, 0, 1, 1).data;
  return `rgb(${red}, ${green}, ${blue})`;
}

/** The picture read at its own size. */
export function useClipPicture(source: MovesSource): ClipPicture {
  const src = fullUrl(source);
  const [read, setRead] = useState<{ size: Size | null; corner: string | null }>({ size: null, corner: null });
  useEffect(() => {
    let isLive = true;
    const image = new Image();
    image.onload = () => {
      if (isLive) setRead({ size: { w: image.naturalWidth, h: image.naturalHeight }, corner: cornerOf(image) });
    };
    image.src = src;
    return () => { isLive = false; };
  }, [src]);
  return { src, ...read };
}

// The fill as the preview paints it: white, the corner's colour, or the checkerboard.
const fillPaint = (fill: CanvasFill, corner: string | null): string =>
  fill === "transparent" ? "var(--checker-ground)" : fill === "corner" && corner ? corner : "#ffffff";

const share = (part: number, whole: number): string => `${(part / whole) * 100}%`;

type PreviewProps = { canvas: ClipCanvas; picture: ClipPicture; small?: boolean };

/** The canvas at the clip's size, scaled to fit, with the picture at its own size inside it where
 * the anchor puts it, its own frame dashed. */
export function CanvasPreview({ canvas, picture, small = false }: PreviewProps): JSX.Element {
  const { size } = picture;
  if (!size) return <div class={"moves-canvas-stage" + (small ? " small" : "")}><span class="hint">{t("reading the picture…")}</span></div>;
  const whole = canvasSize(canvas, size);
  const at = placeOf(canvas.anchor, whole, size);
  return (
    <div class={"moves-canvas-stage" + (small ? " small" : "")}>
      <div class="moves-canvas" role="img" aria-label={t("the clip's canvas")}
        style={`--canvas-w:${whole.w};--canvas-h:${whole.h};--canvas-fill:${fillPaint(canvas.fill, picture.corner)}`}>
        <img class="moves-canvas-pic" src={picture.src} alt="" draggable={false}
          style={`left:${share(at.x, whole.w)};top:${share(at.y, whole.h)};width:${share(size.w, whole.w)};height:${share(size.h, whole.h)}`} />
      </div>
    </div>
  );
}

/** The mono line under the preview: the clip's size, the picture's, where it sits. */
export function canvasLine(canvas: ClipCanvas, size: Size): string {
  const whole = canvasSize(canvas, size);
  return [t("the clip {w} × {h}", whole), t("the character {w} × {h}, as drawn", size),
    canvas.preset === "picture" ? t("nothing round it") : tw(anchorWords(canvas.anchor))].join(" · ");
}

type FieldsProps = { moves: Moves; picture: ClipPicture };

// The width and height: filled from the preset, typed under own, never under the picture's.
function CanvasSides({ moves, picture }: FieldsProps): JSX.Element {
  const { canvas } = moves.session;
  const size = picture.size || { w: 1, h: 1 };
  const whole = canvasSize(canvas, size);
  const isOwn = canvas.preset === "own";
  const typed = (side: "w" | "h", text: string) => moves.update((now) => ({ canvas: { ...now.canvas, own: { ...now.canvas.own, [side]: text } } }));
  return (
    <div class="moves-canvas-sides">
      <NumberField label={t("width")} unit="px" min={size.w} max={MOST_SIDE} disabled={!isOwn || !picture.size}
        value={isOwn ? canvas.own.w : whole.w} onInput={(e) => typed("w", e.currentTarget.value)} />
      <NumberField label={t("height")} unit="px" min={size.h} max={MOST_SIDE} disabled={!isOwn || !picture.size}
        value={isOwn ? canvas.own.h : whole.h} onInput={(e) => typed("h", e.currentTarget.value)} />
    </div>
  );
}

// What the canvas is for, and its section of the guide (canvas 2026-11-16, TA).
const CanvasHelp = (): JSX.Element => <HelpTip title={t("the clip's canvas")} guide={{ page: "app-assets", anchor: "the-clip-s-canvas" }}>
  {t("Each clip is rendered at the canvas's size. Give the character room to reach or jump; the picture is never scaled or cut.")}
</HelpTip>;

/** The clip's canvas: its preset, its size, where the character sits and what is round it. */
export function CanvasFields({ moves, picture }: FieldsProps): JSX.Element {
  const { session, update } = moves;
  const { canvas } = session;
  const setCanvas = (change: Partial<ClipCanvas>) => update((now) => ({ canvas: { ...now.canvas, ...change } }));
  // Own starts from the size shown, so the fields go on from it.
  const choose = (preset: CanvasPreset) => {
    const whole = picture.size ? canvasSize(canvas, picture.size) : null;
    setCanvas(preset === "own" && whole ? { preset, own: { w: String(whole.w), h: String(whole.h) } } : { preset });
  };
  return (
    <div class="moves-canvas-fields" role="group" aria-label={t("the clip's canvas")}>
      <span class="fedit-cap">{t("the clip's canvas")}<CanvasHelp /></span>
      <Segmented wide label={t("the clip's size")} value={canvas.preset} onChange={choose}
        options={PRESETS.map((preset) => ({ value: preset.value, label: tw(preset.label), title: tw(preset.title) }))} />
      <CanvasSides moves={moves} picture={picture} />
      {canvas.preset === "own" && <span class="hint">{t("never smaller than the picture: it is not scaled or cut")}</span>}
      {canvas.preset !== "picture" && <>
        <span class="rot-cap">{t("where the character sits")}</span>
        <AnchorGrid label={t("where the character sits")} value={canvas.anchor} options={ANCHOR_CELLS}
          onChange={(anchor) => setCanvas({ anchor: anchor as CanvasAnchor })} caption={tw(anchorWords(canvas.anchor))} />
        <span class="rot-cap">{t("fill")}</span>
        <Segmented label={t("fill")} value={canvas.fill} onChange={(fill: CanvasFill) => setCanvas({ fill })}
          options={FILLS.map((fill) => ({ value: fill.value, label: tw(fill.label), title: fill.title ? tw(fill.title) : undefined }))} />
      </>}
    </div>
  );
}
