// The picture in the recolour dialog (recolour_picture.tsx): big, in the look in hand, as it is,
// or the two side by side. The look is laid over its pixels as they are shown (colour_paint.ts,
// what edit's canvas does); hovering a group's row lights the group here, and a click on the
// picture picks the group of the pixel under it. The picture itself is never changed.

import type { JSX } from "preact";
import { useEffect, useMemo, useRef } from "../vendor/hooks.module.js";
import { useLoadedImage } from "../lib/load_image.js";
import { Segmented } from "../ui/toggles.js";
import { hexOf } from "./colour_math.js";
import { overOf } from "./colour_paint.js";
import type { ColourWork } from "./colour_work.js";
import { t } from "../lib/i18n.js";

export type ViewMode = "after" | "before" | "both";

// The longest side read for the preview; a bigger picture is shown smaller, its colours as they are.
const MOST = 1024;
// A picture this small is pixel art: shown bigger, its pixels stay square.
const CRISP_UNDER = 384;

// The picture's pixels, its longest side at most MOST.
function pixelsOf(image: HTMLImageElement): ImageData {
  const scale = Math.min(1, MOST / Math.max(image.naturalWidth, image.naturalHeight));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
  canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
  const ctx = canvas.getContext("2d", { willReadFrequently: true })!; // a fresh canvas has a 2d context
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
  return ctx.getImageData(0, 0, canvas.width, canvas.height);
}

// The picture's pixels as the preview reads them; null until it has loaded, or when it cannot.
export function usePixels(url: string): ImageData | null {
  const image = useLoadedImage(url);
  return useMemo(() => (image ? pixelsOf(image) : null), [image]);
}

// Where in `pixels.data` the pixel under the pointer starts, -1 off the picture: the canvas fills
// its box and the picture is fitted inside it (object-fit: contain), so the box is not the picture.
function pixelAt(event: MouseEvent, pixels: ImageData): number {
  const box = (event.currentTarget as HTMLCanvasElement).getBoundingClientRect();
  const scale = Math.min(box.width / pixels.width, box.height / pixels.height);
  const x = Math.floor((event.clientX - box.left - (box.width - pixels.width * scale) / 2) / scale);
  const y = Math.floor((event.clientY - box.top - (box.height - pixels.height * scale) / 2) / scale);
  return x < 0 || y < 0 || x >= pixels.width || y >= pixels.height ? -1 : (y * pixels.width + x) * 4;
}

type ShownProps = { pixels: ImageData; colours: ColourWork; isAfter: boolean; label: string };

// The picture on a canvas: in the look when `isAfter`, the lit group alone bright either way.
function Shown({ pixels, colours, isAfter, label }: ShownProps): JSX.Element {
  const ref = useRef<HTMLCanvasElement | null>(null);
  const { table, lit, sorter } = colours;
  const paint = isAfter ? colours.paint : null;
  const place = table && lit ? table.groups.findIndex((group) => group.id === lit) : -1;
  const over = useMemo(
    () => (sorter && (paint || place >= 0) ? overOf(paint, place >= 0 ? { sorter, place } : null) : null),
    [sorter, paint, place],
  );
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    canvas.width = pixels.width;
    canvas.height = pixels.height;
    const full = { x: 0, y: 0, w: pixels.width, h: pixels.height };
    canvas.getContext("2d")?.putImageData(over ? over(pixels, full) : pixels, 0, 0);
  }, [pixels, over]);
  // The group of the pixel under the pointer is picked; a see-through one picks nothing.
  const handleClick = (event: MouseEvent) => {
    const at = pixelAt(event, pixels);
    if (at >= 0 && pixels.data[at + 3]) colours.pick(colours.groupOf(hexOf(pixels.data[at], pixels.data[at + 1], pixels.data[at + 2])));
  };
  const isSmall = Math.max(pixels.width, pixels.height) <= CRISP_UNDER;
  return <canvas ref={ref} class={"rcp-canvas" + (isSmall ? " crisp" : "")} data-shown={isAfter ? "after" : "before"} role="img" aria-label={label} onClick={handleClick}></canvas>;
}

// `onMode` null: the place says which is shown in its own way.
type RecolourViewProps = { url: string; colours: ColourWork; mode: ViewMode; onMode: ((mode: ViewMode) => void) | null };

// Which of the picture is shown: the look, as it is, or the two side by side; a dialog's pane bar
// draws it apart (`onMode` null here).
export function ViewModes({ mode, onMode }: { mode: ViewMode; onMode: (mode: ViewMode) => void }): JSX.Element {
  const options: Segment[] = [["after", t("recoloured")], ["before", t("as it is")], ["both", t("side by side")]];
  return <Segmented label={t("the picture shown")} value={mode} options={options} onChange={onMode} />;
}

export function RecolourView({ url, colours, mode, onMode }: RecolourViewProps): JSX.Element {
  const pixels = usePixels(url);
  return (
    <div class="rcp-view">
      {onMode && <ViewModes mode={mode} onMode={onMode} />}
      <div class={"rcp-stage" + (mode === "both" ? " both" : "")} title={t("click the picture to pick the group of a colour")}>
        {pixels && mode !== "after" && <Shown pixels={pixels} colours={colours} isAfter={false} label={t("the picture as it is")} />}
        {pixels && mode !== "before" && <Shown pixels={pixels} colours={colours} isAfter label={t("the picture recoloured")} />}
      </div>
    </div>
  );
}
