// A level's tile layers: a tileset (one of the area's tileset backgrounds, cut into `src` px tiles)
// painted into the cells of the level's grid. Here: a tileset's pixels, a layer drawn onto a canvas
// with its seams outlined, and the palette the inspector picks tiles from. The arithmetic (cells,
// the paint tools, the edge check) is tiles_paint.ts.

import type { JSX } from "preact";
import { useEffect, useMemo, useRef, useState } from "../../vendor/hooks.module.js";
import { clamp } from "../../lib/format.js";
import { at, seams } from "./tiles_paint.js";
import type { Seam, Tileset } from "./tiles_paint.js";
import type { Level, Stamp, TileLayer } from "./model.js";
import { t } from "../../lib/i18n.js";

// The largest side a layer's canvas is drawn at; a bigger level is drawn smaller and stretched.
const CANVAS_MAX = 8192;

type Loaded = Omit<Tileset, "src" | "columns" | "rows">;

// A loaded picture's pixels, or null when the browser will not give them (the edge check is then
// left out; painting still works).
function pixelsOf(img: HTMLImageElement): ImageData | null {
  try {
    const canvas = document.createElement("canvas");
    canvas.width = img.naturalWidth;
    canvas.height = img.naturalHeight;
    const g = canvas.getContext("2d") as CanvasRenderingContext2D; // a 2d context is always given
    g.drawImage(img, 0, 0);
    return g.getImageData(0, 0, canvas.width, canvas.height);
  } catch {
    return null;
  }
}

// The tileset's picture and its pixels once loaded, cut into `src` px tiles; null until then.
export function useTileset(image: string | null | undefined, src: number): Tileset | null {
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  useEffect(() => {
    setLoaded(null);
    if (!image) return undefined;
    let isLive = true;
    const img = new Image();
    img.onload = () => { if (isLive) setLoaded({ img, pixels: pixelsOf(img), w: img.naturalWidth, h: img.naturalHeight }); };
    img.src = image;
    return () => { isLive = false; };
  }, [image]);
  return useMemo(() => (loaded && src > 0
    ? { ...loaded, src, columns: Math.max(1, Math.floor(loaded.w / src)), rows: Math.max(1, Math.floor(loaded.h / src)) }
    : null), [loaded, src]);
}

// The layer's tiles onto the canvas, `scale` canvas pixels a game pixel, and its seams outlined.
function drawLayer(canvas: HTMLCanvasElement, layer: TileLayer, set: Tileset | null, found: Seam[], tile: number): void {
  const g = canvas.getContext("2d") as CanvasRenderingContext2D; // a 2d context is always given
  g.clearRect(0, 0, canvas.width, canvas.height);
  if (!set) return;
  g.imageSmoothingEnabled = false;
  for (const [x, y, tx, ty] of layer.cells) {
    if (tx >= set.columns || ty >= set.rows) continue;
    g.drawImage(set.img, tx * set.src, ty * set.src, set.src, set.src, x * tile, y * tile, tile, tile);
  }
  if (!found.length) return;
  g.strokeStyle = getComputedStyle(canvas).getPropertyValue("--accent-warn").trim(); // a seam, in the theme's warn
  g.lineWidth = Math.max(1.5, tile / 8);
  g.beginPath();
  for (const seam of found) {
    if (seam.right) { g.moveTo((seam.x + 1) * tile, seam.y * tile); g.lineTo((seam.x + 1) * tile, (seam.y + 1) * tile); }
    else { g.moveTo(seam.x * tile, (seam.y + 1) * tile); g.lineTo((seam.x + 1) * tile, (seam.y + 1) * tile); }
  }
  g.stroke();
}

type TileLayerCanvasProps = { layer: TileLayer; level: Level; image: string | null; showSeams: boolean };

// One tile layer drawn on a canvas the level's size, and its seams outlined when `showSeams`.
export function TileLayerCanvas({ layer, level, image, showSeams }: TileLayerCanvasProps): JSX.Element {
  const ref = useRef<HTMLCanvasElement | null>(null);
  const set = useTileset(image, layer.src);
  const found = useMemo(() => (showSeams ? seams(layer.cells, set) : []), [layer.cells, set, showSeams]);
  const k = Math.min(1, CANVAS_MAX / level.w, CANVAS_MAX / level.h);
  const width = Math.max(1, Math.round(level.w * k));
  const height = Math.max(1, Math.round(level.h * k));
  useEffect(() => { if (ref.current) drawLayer(ref.current, layer, set, found, level.tile * k); }, [layer.cells, set, found, width, height, level.tile, k]);
  return <canvas ref={ref} class="lv-tiles" width={width} height={height} aria-hidden="true"
    style={`width:${level.w}px;height:${level.h}px`}></canvas>;
}

type TilePaletteProps = {
  set: Tileset | null;
  stamp: Stamp | null;
  solid: number[][];
  isMarking: boolean;
  onStamp: (stamp: Stamp) => void;
  onSolid: (tile: [number, number]) => void;
};

// The block of tiles from `a` to `b`.
const block = (a: [number, number], b: [number, number]): Stamp =>
  ({ tx: Math.min(a[0], b[0]), ty: Math.min(a[1], b[1]), w: Math.abs(a[0] - b[0]) + 1, h: Math.abs(a[1] - b[1]) + 1 });

// The tileset as a grid to pick a stamp from (drag for a block of tiles). With `isMarking`, a click
// makes a tile solid or not instead. `solid` is [[tx, ty]].
export function TilePalette({ set, stamp, solid, isMarking, onStamp, onSolid }: TilePaletteProps): JSX.Element {
  const drag = useRef<[number, number] | null>(null);
  if (!set) return <p class="hint">{t("Loading the tileset…")}</p>;
  const fit = Math.min(4, 248 / set.w);
  const cell = set.src * fit;
  const hard = new Set(solid.map((tile) => at(tile[0], tile[1])));
  const tileOf = (e: PointerEvent): [number, number] => {
    const box = (e.currentTarget as HTMLElement).getBoundingClientRect(); // the palette itself
    return [clamp(Math.floor((e.clientX - box.left) / cell), 0, set.columns - 1), clamp(Math.floor((e.clientY - box.top) / cell), 0, set.rows - 1)];
  };
  const handleDown = (e: PointerEvent): void => {
    if (e.button !== 0) return;
    const tile = tileOf(e);
    if (isMarking) { onSolid(tile); return; }
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId); // the palette itself
    drag.current = tile;
    onStamp(block(tile, tile));
  };
  return (
    <div class="lv-palette" role="grid" aria-label={t("tileset")}
      style={`width:${set.columns * cell}px;height:${set.rows * cell}px;background-image:url("${set.img.src}");` +
        `background-size:${set.w * fit}px ${set.h * fit}px;--cell:${cell}px`}
      onPointerDown={handleDown} onPointerMove={(e) => { if (drag.current) onStamp(block(drag.current, tileOf(e))); }}
      onPointerUp={() => { drag.current = null; }}>
      {[...hard].map((id) => {
        const [tx, ty] = id.split(",").map(Number);
        return tx < set.columns && ty < set.rows && <span key={id} class="lv-pal-solid" title={t("solid")}
          style={`left:${tx * cell}px;top:${ty * cell}px;width:${cell}px;height:${cell}px`}></span>;
      })}
      {stamp && <span class="lv-pal-pick" style={`left:${stamp.tx * cell}px;top:${stamp.ty * cell}px;` +
        `width:${stamp.w * cell}px;height:${stamp.h * cell}px`}></span>}
    </div>
  );
}
