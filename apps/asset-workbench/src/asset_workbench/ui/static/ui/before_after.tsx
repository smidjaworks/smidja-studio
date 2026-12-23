// A picture against the one it was made from (canvas Fn4GGNfo, S1 and S2): `split` draws the
// source over the result, cut at the shared `SplitHandle` (before on the left, after on the
// right); `flicker` swaps them twice a second (once in 1.5 s under reduced motion); `side` puts
// the two side by side. A small chip on the picture says which is which, on the --on-media-* wash. Laid over each other both fill the
// box; side by side they are scaled the same: each is fitted into its cell at the share of it
// that its own size takes of the larger one, so a source half the result's size shows at half
// its size, not blown up to match.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { SplitHandle } from "./split_handle.js";
import { t } from "../lib/i18n.js";
import { classes } from "../lib/format.js";
import { isMotionReduced } from "../lib/motion.js";

export type BeforeAfterView = "split" | "side" | "flicker";

type Side = "before" | "after";
type Size = { w: number; h: number };
type Sizes = Record<Side, Size | null>;

type BeforeAfterProps = { before: string; after: string; view: BeforeAfterView; className?: string };

const other = (side: Side): Side => (side === "before" ? "after" : "before");

// A picture's box as a share of the layer, from the two natural sizes: the larger fills it.
function boxOf(own: Size | null, them: Size | null): string {
  if (!own || !them) return "";
  const width = (own.w / Math.max(own.w, them.w)) * 100;
  const height = (own.h / Math.max(own.h, them.h)) * 100;
  return `width:${width}%;height:${height}%`;
}

// The two natural sizes, read as each picture loads; asked again for other pictures.
function useSizes(before: string, after: string) {
  const [sizes, setSizes] = useState<Sizes>({ before: null, after: null });
  useEffect(() => setSizes({ before: null, after: null }), [before, after]);
  const loaded = (side: Side) => (event: Event) => {
    const image = event.currentTarget as HTMLImageElement;
    setSizes((now) => ({ ...now, [side]: { w: image.naturalWidth, h: image.naturalHeight } }));
  };
  return { box: (side: Side) => boxOf(sizes[side], sizes[other(side)]), loaded };
}

// How long each of two pictures shows while they are swapped in place.
const FLICKER_MS = 500;
const CALM_FLICKER_MS = 1500;
// Which of the two is shown: swapped while `on`, slower where less motion is asked for, and left as
// it is while not.
export function useFlicker(on: boolean): boolean {
  const [isBefore, setBefore] = useState(false);
  useEffect(() => {
    if (!on) return undefined;
    const timer = setInterval(() => setBefore((now) => !now), isMotionReduced() ? CALM_FLICKER_MS : FLICKER_MS);
    return () => clearInterval(timer);
  }, [on]);
  return isBefore;
}

const sideWord = (side: Side): string => (side === "before" ? t("before") : t("after"));

type LayerProps = { src: string; side: Side; box: string; clip?: string; onLoad: (event: Event) => void; isHidden?: boolean };

// One picture on a layer over the whole box: the split cuts the layer, so the cut stands where
// the handle does whatever the picture's own size.
function Layer({ src, side, box, clip = "", onLoad, isHidden = false }: LayerProps): JSX.Element {
  return <div class={"before-after-layer " + side + (isHidden ? " off" : "")} style={clip}>
    <img class="before-after-img" src={src} alt={sideWord(side)} draggable={false} style={box} onLoad={onLoad} />
  </div>;
}

const Chip = ({ side }: { side: Side }): JSX.Element => <span class={"before-after-chip " + side}>{sideWord(side)}</span>;

export function BeforeAfter({ before, after, view, className = "" }: BeforeAfterProps): JSX.Element {
  const [at, setAt] = useState(0.5);
  const { box, loaded } = useSizes(before, after);
  const isBefore = useFlicker(view === "flicker");
  const boxClass = classes("before-after", view, className);
  const srcOf = (side: Side) => (side === "before" ? before : after);
  if (view === "side") {
    return <div class={boxClass} role="group" aria-label={t("before and after")}>
      {(["before", "after"] as const).map((side) => <div key={side} class="before-after-cell">
        <Layer src={srcOf(side)} side={side} box={box(side)} onLoad={loaded(side)} /><Chip side={side} /></div>)}
    </div>;
  }
  // Laid over each other, both fill the box, so the same place in each stands at the same spot.
  const isSplit = view === "split";
  return <div class={boxClass} role="group" aria-label={t("before and after")}>
    <Layer src={after} side="after" box="" onLoad={loaded("after")} isHidden={!isSplit && isBefore} />
    <Layer src={before} side="before" box="" onLoad={loaded("before")} isHidden={!isSplit && !isBefore}
      clip={isSplit ? `clip-path:inset(0 ${(1 - at) * 100}% 0 0)` : ""} />
    {isSplit ? <><Chip side="before" /><Chip side="after" /></> : <Chip side={isBefore ? "before" : "after"} />}
    {isSplit && <SplitHandle at={at} onMove={setAt} label={t("move the split between before and after")} />}
  </div>;
}
