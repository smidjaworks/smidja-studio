// Flipping and turning as the editor runs them (canvas 2026-10-30, 11A + 11B; the arithmetic is
// model/transform.ts): the transform tool, its keys anywhere in edit, the frame's and the
// filmstrip's menus and the "turn by…" dialog all come here.
//
//   frames      this frame and the checked ones, `every` frame, or the frames a menu names: the
//               source and every layer are turned (a `transform` step on each frame's history, all
//               of one action one `group`, so undo takes it back on every frame at once), the
//               anchors with them, the selection too
//   selection   only the selected pixels: lifted from the frame as it shows, the hole cut as erase
//               cuts it, turned about the selection's middle and laid on the paint layer; one patch
//               per frame, the frame's size kept
//
// A set keeps one size. A turn that grows a frame (or swaps its sides) grows every frame of the set
// to the largest, centred, in the same step: the whole set is loaded for it. "crop" never changes a
// size.

import { t, w } from "../../../lib/i18n.js";
import { fullRect } from "./pixels.js";
import * as sel from "./select.js";
import * as marks from "./anchors.js";
import type { MarkEntry } from "./anchors.js";
import { layerFor } from "./model/layers.js";
import type { RoleLayers } from "./model/layers.js";
import { recordTransform } from "./model/history.js";
import { geometry, mapEntry, moveMask, ownSize, resample, transformFrame, turnBy, type Edges } from "./model/transform.js";
import type { Box, Geometry, Spec } from "./model/transform.js";
import { fillRoom } from "./model/canvas.js";
import { ensureLoaded } from "./store.js";
import type { EditStore } from "./store.js";
import type { ToolCtx } from "./tools/index.js";
import type { TransformSettings } from "./settings.js";
import type { Toaster } from "../../../ui/banner.js";
import type { Live } from "./live.js";
import type { Frame, Pixels, Point, Rect, Side } from "./model/types.js";

// What a turn does at the frame's edges, and how a free angle reads its pixels, as the tool and the
// "turn by…" dialog offer them.
export const EDGES: [Edges, string][] = [["grow", w("grow canvas")], ["crop", w("crop")]];
export const TURN_PIXELS: [string, string][] = [["nearest", w("nearest")], ["smooth", w("smooth")]];

let GROUP = 0;
// A step on several frames that undo takes as one (model/history.ts stepGroup): its number.
export const nextGroup = (): number => ++GROUP;
const PAD: Spec = { flip: null, angle: 0 };

export type TransformingEnv = {
  bump: () => void;
  ctx: ToolCtx;
  finishOps: (frames: Frame[]) => void;
  folder: string;
  frameCount: () => number;
  live: Live;
  setBusy: StateSetter<boolean>;
  showBanner: Toaster;
  store: EditStore;
  targetFrames: () => Frame[];
  targetIndices: () => number[];
};

// The frame as a free turn would leave it: its picture, its size, where its corner sits on the frame.
export type TurnPreview = { data: Pixels; width: number; height: number; dx: number; dy: number };
type TransformKnobs = Partial<TransformSettings>;
// What a turn lands on: this frame and the checked, the selected pixels, or every frame.
type TransformOn = "frame" | "selection" | "every";

export type Transforming = {
  apply: (spec: Spec, on?: TransformOn, indices?: number[] | null, knobs?: TransformKnobs | null) => Promise<void>;
  byKey: (spec: Spec) => Promise<void>;
  boxOf: (frame: Frame | null | undefined) => Rect | null;
  previewOf: (frame: Frame, angle: number) => TurnPreview;
  bump: () => void;
};

// -180 to 180, to a tenth of a degree.
export const angleOf = (a: number | string | null): number => Math.round(((((Number(a) || 0) % 360) + 540) % 360 - 180) * 10) / 10;

// What the history and the menus call a spec.
export function labelOf(spec: Spec): string {
  if (spec.flip === "x") return t("flip across");
  if (spec.flip === "y") return t("flip down");
  const a = angleOf(spec.angle);
  if (a === -90) return t("turn left 90°");
  if (a === 90) return t("turn right 90°");
  if (a === -180) return t("turn 180°");
  return t("turn {angle}°", { angle: a });
}

const centreOf = (r: Rect): Point => ({ x: r.x + r.w / 2, y: r.y + r.h / 2 });
const rolesOf = (f: Frame): RoleLayers => ({ cut: layerFor(f, "cut"), paint: layerFor(f, "paint"), paints: layerFor(f, "paints") });
// A frame's selection is never empty: hold() drops one with no pixel, so it has a box.
const selectionBox = (f: Frame, selection: Uint8Array): Rect => sel.rectOf(selection, f.width)!; // a held selection has a pixel

// `moved` laid over the paint layer, as a pixel over another.
function layOnPaint(paint: Pixels, moved: Pixels): void {
  for (let j = 0; j < moved.length; j += 4) {
    const sa = moved[j + 3] / 255;
    if (!sa) continue;
    const da = (paint[j + 3] / 255) * (1 - sa);
    const oa = sa + da;
    for (let c = 0; c < 3; c++) paint[j + c] = (moved[j + c] * sa + paint[j + c] * da) / oa;
    paint[j + 3] = oa * 255;
  }
}

// The selected pixels of `f` turned by `g` onto its paint layer (layers: the cut, the paint and every
// paint layer, as ROLES name them); the selection where they landed.
function liftAndTurn(f: Frame, layers: RoleLayers, selection: Uint8Array, g: Geometry, smooth: boolean): Uint8Array {
  const shown = sel.shown(f);
  const lifted = new Uint8ClampedArray(shown.length);
  for (let i = 0; i < selection.length; i++) {
    if (selection[i]) lifted.set(shown.subarray(i * 4, i * 4 + 4), i * 4);
  }
  const moved = resample(lifted, 4, g, smooth);
  const landed = moveMask(selection, g);
  sel.eraseSelected(layers, selection);
  layOnPaint(layers.paint.data, moved);
  return landed;
}

// One frame's marks replaced (undefined takes them off), as the anchors keep them.
function setMarks(store: EditStore, index: number, entry: MarkEntry | undefined): void {
  const held = store.anchors || marks.empty();
  const frames = { ...held.frames };
  if (entry) frames[index] = entry;
  else delete frames[index];
  store.anchors = { ...held, frames };
}

// `f` turned by `g` as one step of `group`, its marks and its selection with it; `fill` colours the
// room round it (the canvas tool), else that is see-through.
export function land(store: EditStore, f: Frame, g: Geometry, label: string, group: number, smooth: boolean, fill: number[] | null = null): void {
  const index = f.index;
  const marksBefore = store.anchors ? store.anchors.frames[index] : undefined;
  const marksAfter = marksBefore ? mapEntry(marksBefore, g) : undefined;
  const selBefore = f.selection || null;
  const selAfter = selBefore ? moveMask(selBefore, g) : null;
  const also = (frame: Frame, side: Side) => {
    sel.hold(frame, side === "after" ? selAfter : selBefore);
    if (marksBefore) setMarks(store, index, side === "after" ? marksAfter : marksBefore);
  };
  recordTransform(f, label, group, (frame) => {
    transformFrame(frame, g, smooth);
    if (fill) fillRoom(frame, g, fill);
  }, also);
  also(f, "after");
}

// The selected pixels of `frames` turned, one patch each.
function turnSelections(ctx: ToolCtx, frames: Frame[], spec: Spec, smooth: boolean): void {
  const session = ctx.doc.edit(frames, ["cut", "paint", "paints"]);
  for (const target of session.targets) {
    const f = target.frame;
    const selection = f.selection!; // only frames with a selection were handed to the session
    const g = geometry(f.width, f.height, spec, "crop", null, centreOf(selectionBox(f, selection)));
    sel.hold(f, liftAndTurn(f, target.layers, selection, g, smooth));
    session.touched(target, fullRect(f));
  }
  ctx.doc.commit(session, labelOf(spec));
}

export const everyIndex = (env: TransformingEnv): number[] => Array.from({ length: env.frameCount() }, (_, i) => i);

export async function loadFrames(env: TransformingEnv, indices: number[]): Promise<Frame[]> {
  const frames: Frame[] = [];
  for (const index of indices) frames.push(await ensureLoaded(env.folder, index));
  return frames;
}

// A size that changes changes the set's: every frame grows to the largest, centred. The canvas
// they grow to and the frames not turned that grow to it; no canvas when no size changes.
async function grownSet(env: TransformingEnv, frames: Frame[], own: Map<Frame, Box>): Promise<{ canvas: Box | null; padded: Frame[] }> {
  if (!frames.some((f) => own.get(f)!.w !== f.width || own.get(f)!.h !== f.height)) return { canvas: null, padded: [] }; // every frame turned has its size in `own`
  const set = await loadFrames(env, everyIndex(env));
  const after = set.map((f) => own.get(f) || { w: f.width, h: f.height });
  const canvas = { w: Math.max(...after.map((a) => a.w)), h: Math.max(...after.map((a) => a.h)) };
  return { canvas, padded: set.filter((f) => !own.has(f) && (f.width !== canvas.w || f.height !== canvas.h)) };
}

// Whole frames turned: `wanted` by `spec`, and the rest of the set grown with them when they grow.
async function turnFrames(env: TransformingEnv, spec: Spec, wanted: number[], knobs: TransformSettings): Promise<void> {
  const smooth = knobs.pixels === "smooth";
  const frames = await loadFrames(env, wanted);
  const own = new Map(frames.map((f) => [f, ownSize(f.width, f.height, spec, knobs.edges)]));
  const { canvas, padded } = await grownSet(env, frames, own);
  const group = nextGroup();
  for (const f of frames) land(env.store, f, geometry(f.width, f.height, spec, knobs.edges, canvas), labelOf(spec), group, smooth);
  const grown = t("canvas grown to {width}×{height}", { width: canvas ? canvas.w : 0, height: canvas ? canvas.h : 0 });
  for (const f of padded) land(env.store, f, geometry(f.width, f.height, PAD, "grow", canvas), grown, group, false);
  env.finishOps([...frames, ...padded]);
}

// `spec` on `on` ("frame": this frame and the checked, "selection", "every"), or on `indices`;
// `knobs` (edges, pixels) over the tool's.
async function apply(env: TransformingEnv, spec: Spec, on: TransformOn = "frame", indices: number[] | null = null, knobs: TransformKnobs | null = null): Promise<void> {
  const set = { ...env.live.current.settings.transform, ...(knobs || {}) };
  if (on === "selection" && !indices) {
    const frames = env.targetFrames().filter((f) => f.selection);
    if (!frames.length) {
      env.showBanner.error(t("select some pixels first, or turn the whole frame"));
      return;
    }
    turnSelections(env.ctx, frames, spec, set.pixels === "smooth");
    return;
  }
  const wanted = indices || (on === "every" ? everyIndex(env) : env.targetIndices());
  env.setBusy(true);
  try {
    await turnFrames(env, spec, wanted, set);
  } catch (error) {
    env.showBanner.error(error as Error); // whatever a load or a turn throws is shown as it is
  } finally {
    env.setBusy(false);
  }
}

// What a free turn turns about, in the frame's pixels, and the box drawn round it: the selection's
// when this frame has one, else the frame's.
function boxOf(f: Frame | null | undefined): Rect | null {
  if (!f) return null;
  const r = f.selection ? sel.rectOf(f.selection, f.width) : null;
  return r || { x: 0, y: 0, w: f.width, h: f.height };
}

// The frame on the canvas as a free turn by `angle` would leave it, for the preview: the picture,
// its size, and where its corner sits on the frame (dx, dy in the frame's pixels).
function previewOf(env: TransformingEnv, f: Frame, angle: number): TurnPreview {
  const set = env.live.current.settings.transform;
  const smooth = set.pixels === "smooth";
  const spec = turnBy(angle);
  if (f.selection) {
    const clone = { ...f, source: f.source, layers: f.layers.map((l) => ({ ...l, data: l.data.slice() })) };
    const g = geometry(f.width, f.height, spec, "crop", null, centreOf(selectionBox(f, f.selection)));
    liftAndTurn(clone, rolesOf(clone), f.selection, g, smooth);
    return { data: sel.shown(clone), width: f.width, height: f.height, dx: 0, dy: 0 };
  }
  const g = geometry(f.width, f.height, spec, set.edges);
  return { data: resample(sel.shown(f), 4, g, smooth), width: g.W, height: g.H, dx: -g.ox, dy: -g.oy };
}

export function makeTransforming(env: TransformingEnv): Transforming {
  return {
    apply: (spec, on, indices, knobs) => apply(env, spec, on, indices, knobs),
    // A flip or a turn, by the tool or its keys anywhere in edit: on the selection when this frame
    // has one, else on this frame and the checked.
    byKey: (spec) => {
      const here = env.store.frames.get(env.live.current.active);
      return apply(env, spec, here && here.selection ? "selection" : "frame");
    },
    boxOf,
    previewOf: (f, angle) => previewOf(env, f, angle),
    bump: env.bump,
  };
}
