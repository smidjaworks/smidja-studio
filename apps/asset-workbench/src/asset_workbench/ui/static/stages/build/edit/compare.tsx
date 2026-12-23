// "compare methods": the workspace swapped for the active frame keyed every
// way background-remover can, side by side. Every tile shows the same spot
// at the same zoom -- drag or wheel any one and they all follow -- so an edge
// can be judged across methods. "use this" hands the method back to the page,
// which sets the panel to it and keys the frames the button would.
//
// The tiles are the server's own key (the route the panel's button uses),
// under the panel's other knobs, so tolerance and colour still count here.

import type { JSX, RefObject } from "preact";
import { useEffect, useLayoutEffect, useRef, useState } from "../../../vendor/hooks.module.js";
import { clamp } from "../../../lib/format.js";
import { wheelStep } from "../../../lib/view.js";
import { routes } from "./routes.js";
import { imageDataOf } from "./pixels.js";
import { ZoomBox } from "../zoom_box.js";
import type { Size } from "./model/types.js";
import { MAX_ZOOM, MIN_ZOOM } from "./view.js";
import { errorText, t, tw, w } from "../../../lib/i18n.js";

// What is compared: a method, and whether it snaps to the art's grid first.
export type Variant = { id: string; method: string; grid: string; label: string };
export const VARIANTS: Variant[] = [
  { id: "smooth", method: "smooth", grid: "off", label: w("smooth") },
  { id: "pixel", method: "pixel", grid: "off", label: w("pixel") },
  { id: "pixel-grid", method: "pixel", grid: "auto", label: w("pixel · grid") },
  { id: "halo", method: "halo", grid: "off", label: w("halo") },
  { id: "halo-grid", method: "halo", grid: "auto", label: w("halo · grid") },
  { id: "checker", method: "checker", grid: "auto", label: w("checker · grid") },
  { id: "outline", method: "outline", grid: "auto", label: w("outline · grid") },
];

// Sliders fire on every step; wait for the hand to rest before keying seven times.
const SETTLE_MS = 250;

// A keyed tile: its picture and what it says, or why the method refused the frame.
type Tile = { url?: string; cleared?: number; faded?: number; error?: string };
type Tiles = Record<string, Tile>;
// The spot every tile shows: the zoom and the frame pixel in the middle.
type CompareSpot = { z: number; cx: number; cy: number };
type Knobs = Record<string, string | number | boolean>;

// What the keyed picture says about itself: how much went, how much half-went.
function measure(data: ImageData): { cleared: number; faded: number } {
  let gone = 0;
  let faded = 0;
  const px = data.data;
  for (let i = 3; i < px.length; i += 4) {
    gone += 255 - px[i];
    if (px[i] > 0 && px[i] < 255) faded += 1;
  }
  return { cleared: gone / (255 * (px.length / 4)), faded };
}

// Every variant keyed, its tile set as it comes; `urls` collects the pictures to let go of.
// `keyed` asks for one variant's picture (the frame and the stage's revision are the caller's).
function keyAll(keyed: (variant: Variant) => Promise<Blob>, urls: string[], isCancelled: () => boolean, setTiles: StateSetter<Tiles>): void {
  VARIANTS.forEach((variant) => {
    keyed(variant)
      .then(async (blob) => {
        const stats = measure(await imageDataOf(blob));
        if (isCancelled()) return; // its tiles are gone, and what they held let go of: no picture to make
        const url = URL.createObjectURL(blob);
        urls.push(url);
        setTiles((was) => ({ ...was, [variant.id]: { url, ...stats } }));
      })
      .catch((error: unknown) => {
        if (!isCancelled()) setTiles((was) => ({ ...was, [variant.id]: { error: errorText(error) } }));
      });
  });
}

function useKeyedTiles(index: number, knobsFor: (variant: Variant) => Knobs, baseKey: string, revision: string): Tiles {
  const [tiles, setTiles] = useState<Tiles>({});
  useEffect(() => {
    let cancelled = false;
    const urls: string[] = [];
    setTiles({});
    const keyed = (variant: Variant) => routes.keyed(index, knobsFor(variant), revision);
    const timer = setTimeout(() => keyAll(keyed, urls, () => cancelled, setTiles), SETTLE_MS);
    return () => {
      cancelled = true;
      clearTimeout(timer);
      urls.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [index, baseKey]);
  return tiles;
}

const clampZoom = (z: number): number => clamp(z, MIN_ZOOM, MAX_ZOOM);

// The spot every tile shows, and the wheel, the drag and the zoom chip that move it.
function useCompareSpot(frame: Size, grid: RefObject<HTMLDivElement | null>) {
  const [view, setView] = useState<CompareSpot>({ z: 1, cx: frame.width / 2, cy: frame.height / 2 });
  const drag = useRef<{ x: number; y: number } | null>(null);
  // Fit the whole frame in a tile the first time, as the workspace fits it.
  useLayoutEffect(() => {
    const tile = grid.current && grid.current.querySelector(".compare-view");
    if (!tile) return;
    const z = Math.min((tile.clientWidth - 16) / frame.width, (tile.clientHeight - 16) / frame.height);
    setView({ z: z >= 1 ? Math.floor(z) : Math.max(MIN_ZOOM, z), cx: frame.width / 2, cy: frame.height / 2 });
  }, [frame.width, frame.height]);
  const handleWheel = (event: WheelEvent) => {
    event.preventDefault();
    const r = (event.currentTarget as HTMLElement).getBoundingClientRect(); // the tile's view the handler is on
    const dx = event.clientX - r.left - r.width / 2;
    const dy = event.clientY - r.top - r.height / 2;
    const factor = wheelStep(event);
    // Keep the pixel under the pointer where it is.
    setView((v) => {
      const z = clampZoom(v.z * factor);
      return { z, cx: v.cx + dx / v.z - dx / z, cy: v.cy + dy / v.z - dy / z };
    });
  };
  const handlePointerDown = (event: PointerEvent) => {
    if (event.button !== 0 && event.button !== 1) return;
    (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId); // the tile's view the handler is on
    drag.current = { x: event.clientX, y: event.clientY };
  };
  const handlePointerMove = (event: PointerEvent) => {
    if (!drag.current) return;
    const dx = event.clientX - drag.current.x;
    const dy = event.clientY - drag.current.y;
    drag.current = { x: event.clientX, y: event.clientY };
    setView((v) => ({ ...v, cx: v.cx - dx / v.z, cy: v.cy - dy / v.z }));
  };
  const handlePointerUp = () => {
    drag.current = null;
  };
  const zoomCentre = (factor: number) => setView((v) => ({ ...v, z: clampZoom(v.z * factor) }));
  return { view, zoomCentre, pointer: { onWheel: handleWheel, onPointerDown: handlePointerDown, onPointerMove: handlePointerMove, onPointerUp: handlePointerUp, onPointerCancel: handlePointerUp } };
}

type ComparePointer = ReturnType<typeof useCompareSpot>["pointer"];

type CompareTileProps = {
  variant: Variant;
  tile: Tile | undefined;
  isOn: boolean;
  busy: boolean;
  picture: string;
  pointer: ComparePointer;
  onUse: (variant: Variant) => void;
};

function CompareTile({ variant, tile, isOn, busy, picture, pointer, onUse }: CompareTileProps): JSX.Element {
  const url = tile && tile.url;
  return (
    <div class={"compare-tile" + (isOn ? " on" : "")} data-variant={variant.id}>
      <div class="compare-view" {...pointer}>
        {url && <img src={url} alt={t("{method} on this frame", { method: tw(variant.label) })} style={picture} draggable={false} />}
        {!tile && <span class="compare-note">{t("keying…")}</span>}
      </div>
      <div class="compare-foot">
        <span class="compare-name">{tw(variant.label)}</span>
        <span class="compare-stat">
          {tile && url ? t("{pct}% cleared", { pct: Math.round(tile.cleared! * 100) }) + (tile.faded ? " · " + t("{n} faded", { n: tile.faded }) : "") : "" /* a keyed tile has its stats */}
        </span>
        <span class="grow"></span>
        <button type="button" class={"btn small " + (isOn ? "filled" : "tonal")} disabled={busy || !url} onClick={() => onUse(variant)}>
          {isOn ? t("in use") : t("use this")}
        </button>
      </div>
    </div>
  );
}

type CompareViewProps = {
  index: number;
  frame: Size;
  frameCount: number;
  knobsFor: (variant: Variant) => Knobs;
  baseKey: string;
  // The edit stage's revision the frames are read at (the keyed tiles are looks, lib/looks.ts).
  revision: string;
  inUse: string | undefined;
  busy: boolean;
  onUse: (variant: Variant) => void;
  onClose: () => void;
};

export function CompareView({ index, frame, frameCount, knobsFor, baseKey, revision, inUse, busy, onUse, onClose }: CompareViewProps): JSX.Element {
  const tiles = useKeyedTiles(index, knobsFor, baseKey, revision);
  const grid = useRef<HTMLDivElement | null>(null);
  const { view, zoomCentre, pointer } = useCompareSpot(frame, grid);
  // A method that refused this frame (a checkerboard key on a flat border)
  // leaves the grid and says why in the header, so the rest stay in two rows.
  const refused = VARIANTS.filter((v) => tiles[v.id] && tiles[v.id].error);
  const shown = VARIANTS.filter((v) => !refused.includes(v));
  const columns = `grid-template-columns:repeat(${shown.length > 6 ? 4 : 3}, minmax(0, 1fr))`;
  const picture = `width:${frame.width * view.z}px;height:${frame.height * view.z}px;` +
    `transform:translate(${-view.cx * view.z}px, ${-view.cy * view.z}px)`;
  return (
    <div class="compare">
      <div class="compare-head">
        <span class="compare-title">{t("compare methods")}</span>
        <span class="compare-meta">{t("frame {n} / {count} · drag or scroll any tile and they all follow", { n: index + 1, count: frameCount })}</span>
        <span class="grow"></span>
        {refused.map((v) => <span key={v.id} class="compare-meta compare-refused" title={tiles[v.id].error}>
          {tw(v.label)}: {tiles[v.id].error!.split(";")[0] /* a refused tile has its error */}
        </span>)}
        <ZoomBox zoom={view.z} onZoom={zoomCentre} />
        <button type="button" class="btn tonal small" onClick={onClose}>{t("close")}</button>
      </div>
      <div class="compare-grid" ref={grid} style={columns}>
        {shown.map((variant) => <CompareTile key={variant.id} variant={variant} tile={tiles[variant.id]} isOn={inUse === variant.id}
          busy={busy} picture={picture} pointer={pointer} onUse={onUse} />)}
      </div>
    </div>
  );
}
