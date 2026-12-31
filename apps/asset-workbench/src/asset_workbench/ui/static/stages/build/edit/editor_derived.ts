// What the edit stage's render reads off its state: the batch and what it is called, whether undo
// and redo can go, a frame's thumb and its picture in a dialog, which frames are cleaned, the *work on* row, and a history row's jump.

import { routes } from "./routes.js";
import { bgKnobs } from "./settings.js";
import type { EditSettings } from "./settings.js";
import { canRedo, canUndo, jumpTo, touched } from "./store.js";
import type { EditStore } from "./store.js";
import { redoable, undoable } from "./model/layout.js";
import { toolById } from "./tools/index.js";
import type { CanvasBar } from "./tools/index.js";
import type { Editor } from "./editor.js";
import type { Scope } from "./panel_parts.js";
import type { StepTarget } from "./set_steps.js";
import type { Frame } from "./model/types.js";
import { pictureOf } from "./pixels.js";
import { isKeyColour, toHex } from "../../../ui/color_model.js";
import type { Rgb } from "../../../ui/color_model.js";
import { t } from "../../../lib/i18n.js";

// The frames a stroke lands on beyond this one, and what the buttons call them.
export function batchOf(e: Editor): { isBatch: boolean; batchCount: number; target: string } {
  const { checked, active } = e;
  const batchCount = e.work.pointer.targetIndices().length;
  return {
    isBatch: checked.size > 1 || (checked.size === 1 && !checked.has(active)),
    batchCount,
    target: batchCount > 1 ? t("{n} frames", { n: batchCount }) : t("this frame"),
  };
}

// Whether undo (dir -1) or redo (1) has a step to take: the frame's, the layout's or the tool's own.
export function canStep(e: Editor, dir: number): boolean {
  const own = toolById(e.settings.tool).history;
  const frameCan = dir < 0 ? canUndo(e.frame) : canRedo(e.frame);
  const layoutCan = dir < 0 ? !!undoable(e.store.layout) : !!redoable(e.store.layout, e.store.frames);
  return frameCan || layoutCan || (!!own && own.can(e.work.ctx, dir));
}

// The canvas tool's part of the options bar.
export function canvasBarOf(e: Editor): CanvasBar | null {
  if (!e.frame || !e.sizing.isOn) return null;
  return { sizing: e.sizing, from: `${e.frame.width}×${e.frame.height}`, busy: e.busy, apply: e.work.applyCanvas };
}

// Compare keys the frame under the panel's knobs, each method and grid in turn.
export const compareKeyOf = (settings: EditSettings): string => JSON.stringify({ ...bgKnobs(settings.bg), method: null, grid: null });

// A frame's picture as the filmstrip shows it: its edited pixels once touched, else the server's.
export function thumbOf(store: EditStore, index: number): string {
  const loaded = store.frames.get(index);
  return loaded && loaded.thumb ? loaded.thumb : routes.sourceUrl(index, 128, store.revision);
}

// Each frame's pictures by width, for as long as the frame and the set's layout stay as they were drawn.
const PICTURES = new WeakMap<Frame, { drawn: string; byWidth: Map<number, string> }>();

// A frame's picture at most `width` wide as a save would write it, for the dialogs that show the
// set: with its hand work once it carries any (a cut frame's original still has its background),
// else the server's.
export function shownUrl(store: EditStore, index: number, width: number): string {
  const frame = store.frames.get(index);
  if (!frame || !touched(frame)) return routes.sourceUrl(index, width, store.revision);
  const drawn = `${frame.version}:${store.layout.version}`;
  let held = PICTURES.get(frame);
  if (!held || held.drawn !== drawn) PICTURES.set(frame, held = { drawn, byWidth: new Map() });
  const url = held.byWidth.get(width) ?? pictureOf(frame, width);
  held.byWidth.set(width, url);
  return url;
}

// Under this a pixel is see-through (frame-sizer's `SEE_THROUGH`): image models save whole pictures
// a shade under opaque.
const SEE_THROUGH = 128;

// Whether the frame as it came has no see-through pixel: only then is there a background to key
// for the method tiles (a cut frame is refused). Worked out once per frame.
export function opaqueSource(f: Frame): boolean {
  if (f.opaqueSource === undefined) {
    f.opaqueSource = true;
    for (let i = 3; i < f.orig.length; i += 4) {
      if (f.orig[i] < SEE_THROUGH) {
        f.opaqueSource = false;
        break;
      }
    }
  }
  return f.opaqueSource;
}

// The commonest colour of a picture's four outermost rings of pixels: the mean of the fullest bin of
// near shades, since a model paints a flat background with some noise and shades the last pixel most.
// The server reads a render's alike (features/make/backgrounds.py: two rings of a small copy).
const RING = 4;
function borderColour(pixels: ArrayLike<number>, width: number, height: number): Rgb {
  const bins = new Map<number, { n: number; r: number; g: number; b: number }>();
  let main = { n: 0, r: 0, g: 0, b: 0 };
  const count = (x: number, y: number): void => {
    const i = (y * width + x) * 4;
    const [r, g, b] = [pixels[i], pixels[i + 1], pixels[i + 2]];
    const code = ((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3);
    const bin = bins.get(code) || { n: 0, r: 0, g: 0, b: 0 };
    bins.set(code, bin);
    bin.n += 1; bin.r += r; bin.g += g; bin.b += b;
    if (bin.n > main.n) main = bin;
  };
  for (let y = 0; y < height; y++) {
    const isEdgeRow = y < RING || y >= height - RING;
    for (let x = 0; x < width; x++) {
      if (!isEdgeRow && x === RING) x = Math.max(RING, width - RING);
      count(x, y);
    }
  }
  const mean = (sum: number): number => Math.round(sum / Math.max(1, main.n));
  return { r: mean(main.r), g: mean(main.g), b: mean(main.b) };
}

// The frame's own background as a hex, when it is a colour to key by (read off its border, before
// any edit); null for any other, and for a frame already cut. Worked out once per frame.
export function keyBackdrop(f: Frame): string | null {
  if (f.keyBackdrop === undefined) {
    const rgb = opaqueSource(f) ? borderColour(f.orig, f.origSize.width, f.origSize.height) : null;
    f.keyBackdrop = rgb && isKeyColour(rgb) ? toHex(rgb) : null;
  }
  return f.keyBackdrop;
}

// Cleaned: a frame held with a key or hand work.
export const cleanedOf = (store: EditStore): Set<number> =>
  new Set([...store.frames.values()].filter((f) => f.sourceOp || touched(f)).map((f) => f.index));

// The *work on* row: the frames every tab and tool act on, which are the filmstrip's checks (this
// frame and the checked ones): "this frame" unchecks, "checked" puts back the last partial batch,
// "all" checks every frame. It reads the checks, as the filmstrip's count does.
export function frameScope(e: Editor): Scope {
  const { checked, frames, setChecked } = e;
  const lastBatch = checked.size > 0 && checked.size < frames.length ? checked : e.lastChecked.current;
  return {
    label: t("work on"),
    lead: t("work on"),
    value: frames.length > 0 && checked.size === frames.length ? "all" : checked.size > 0 ? "checked" : "frame",
    options: [
      ["frame", t("this frame")],
      { value: "checked", label: t("{n} checked", { n: lastBatch.size }), disabled: lastBatch.size === 0 },
      ["all", t("all {n}", { n: frames.length })],
    ],
    onChange: (to) => {
      if (to === "frame") setChecked(new Set());
      else if (to === "all") e.work.pointer.checkAll();
      else setChecked(new Set(lastBatch));
    },
  };
}

// Every frame of a step to it, the first of them shown.
export function jumpAt(e: Editor, targets: StepTarget[]): void {
  const moved = targets.flatMap((target) => {
    const f = e.store.frames.get(target.index);
    return f ? [{ f, cursor: target.cursor }] : [];
  });
  if (!moved.length) return;
  moved.forEach(({ f, cursor }) => jumpTo(f, cursor));
  e.work.pointer.finishOps(moved.map(({ f }) => f));
  e.setActive(targets[0].index);
}
