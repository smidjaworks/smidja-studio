"use strict";

// Flipping and turning as the editor runs them (canvas 2026-10-30, 11A + 11B; the arithmetic is
// model/transform.js): the transform tool, its keys anywhere in edit, the frame's and the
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

import { t } from "../../../lib/i18n.js";
import { fullRect } from "./pixels.js";
import * as sel from "./select.js";
import * as marks from "./anchors.js";
import { layerFor } from "./model/layers.js";
import { recordTransform } from "./model/history.js";
import { geometry, mapEntry, moveMask, ownSize, resample, transformFrame, turnBy } from "./model/transform.js";
import { ensureLoaded } from "./store.js";

let GROUP = 0;
const PAD = { flip: null, angle: 0 };

// -180 to 180, to a tenth of a degree.
export const angleOf = (a) => Math.round(((((Number(a) || 0) % 360) + 540) % 360 - 180) * 10) / 10;

// What the history and the menus call a spec.
export function labelOf(spec) {
  if (spec.flip === "x") return t("flip across");
  if (spec.flip === "y") return t("flip down");
  const a = angleOf(spec.angle);
  if (a === -90) return t("turn left 90°");
  if (a === 90) return t("turn right 90°");
  if (a === -180) return t("turn 180°");
  return t("turn {angle}°", { angle: a });
}

const centreOf = (r) => ({ x: r.x + r.w / 2, y: r.y + r.h / 2 });
const rolesOf = (f) => ({ cut: layerFor(f, "cut"), paint: layerFor(f, "paint"), paints: layerFor(f, "paints") });

// The selected pixels of `f` turned by `g` onto its paint layer (layers: the cut, the paint and every
// paint layer, as ROLES name them); the selection where they landed.
function liftAndTurn(f, layers, selection, g, smooth) {
  const shown = sel.shown(f);
  const lifted = new Uint8ClampedArray(shown.length);
  for (let i = 0; i < selection.length; i++) {
    if (selection[i]) lifted.set(shown.subarray(i * 4, i * 4 + 4), i * 4);
  }
  const moved = resample(lifted, 4, g, smooth);
  const landed = moveMask(selection, g);
  sel.eraseSelected(f, layers, selection);
  const paint = layers.paint.data;
  for (let j = 0; j < moved.length; j += 4) {
    const sa = moved[j + 3] / 255;
    if (!sa) continue;
    const da = (paint[j + 3] / 255) * (1 - sa);
    const oa = sa + da;
    for (let c = 0; c < 3; c++) paint[j + c] = (moved[j + c] * sa + paint[j + c] * da) / oa;
    paint[j + 3] = oa * 255;
  }
  return landed;
}

export function makeTransforming(env) {
  const { bump, ctx, finishOps, folder, frameCount, live, setBusy, showBanner, store, targetFrames, targetIndices } = env;

  const settings = () => live.current.settings.transform;

  // One frame's marks replaced (undefined takes them off), as the anchors keep them.
  function setMarks(index, entry) {
    const held = store.anchors || marks.empty();
    const frames = { ...held.frames };
    if (entry) frames[index] = entry;
    else delete frames[index];
    store.anchors = { ...held, frames };
  }

  // `f` turned by `g` as one step of `group`, its marks and its selection with it.
  function land(f, g, label, group, smooth) {
    const index = f.index;
    const marksBefore = store.anchors ? store.anchors.frames[index] : undefined;
    const marksAfter = marksBefore ? mapEntry(marksBefore, g) : undefined;
    const selBefore = f.selection || null;
    const selAfter = selBefore ? moveMask(selBefore, g) : null;
    const also = (frame, side) => {
      sel.hold(frame, side === "after" ? selAfter : selBefore);
      if (marksBefore) setMarks(index, side === "after" ? marksAfter : marksBefore);
    };
    recordTransform(f, label, group, (frame) => transformFrame(frame, g, smooth), also);
    also(f, "after");
  }

  // The selected pixels of `frames` turned, one patch each.
  function turnSelections(frames, spec, smooth) {
    const session = ctx.doc.edit(frames, ["cut", "paint", "paints"]);
    for (const target of session.targets) {
      const f = target.frame;
      const g = geometry(f.width, f.height, spec, "crop", null, centreOf(sel.rectOf(f.selection, f.width)));
      sel.hold(f, liftAndTurn(f, target.layers, f.selection, g, smooth));
      session.touched(target, fullRect(f));
    }
    ctx.doc.commit(session, labelOf(spec));
  }

  // `spec` on `on` ("frame": this frame and the checked, "selection", "every"), or on `indices`;
  // `knobs` (edges, pixels) over the tool's.
  async function apply(spec, on = "frame", indices = null, knobs = null) {
    const s = { ...settings(), ...(knobs || {}) };
    const smooth = s.pixels === "smooth";
    if (on === "selection" && !indices) {
      const frames = targetFrames().filter((f) => f.selection);
      if (!frames.length) {
        showBanner.error(t("select some pixels first, or turn the whole frame"));
        return;
      }
      turnSelections(frames, spec, smooth);
      return;
    }
    const all = () => Array.from({ length: frameCount() }, (_, i) => i);
    const wanted = indices || (on === "every" ? all() : targetIndices());
    setBusy(true);
    try {
      const frames = [];
      for (const index of wanted) frames.push(await ensureLoaded(folder, index));
      const own = new Map(frames.map((f) => [f, ownSize(f.width, f.height, spec, s.edges)]));
      // A size that changes changes the set's: every frame grows to the largest, centred.
      let canvas = null;
      let padded = [];
      if (frames.some((f) => own.get(f).w !== f.width || own.get(f).h !== f.height)) {
        const set = [];
        for (const index of all()) set.push(await ensureLoaded(folder, index));
        const after = set.map((f) => own.get(f) || { w: f.width, h: f.height });
        canvas = { w: Math.max(...after.map((a) => a.w)), h: Math.max(...after.map((a) => a.h)) };
        padded = set.filter((f) => !own.has(f) && (f.width !== canvas.w || f.height !== canvas.h));
      }
      const group = ++GROUP;
      for (const f of frames) land(f, geometry(f.width, f.height, spec, s.edges, canvas), labelOf(spec), group, smooth);
      const grown = t("canvas grown to {width}×{height}", { width: canvas ? canvas.w : 0, height: canvas ? canvas.h : 0 });
      for (const f of padded) land(f, geometry(f.width, f.height, PAD, "grow", canvas), grown, group, false);
      finishOps([...frames, ...padded]);
    } catch (error) {
      showBanner.error(error);
    } finally {
      setBusy(false);
    }
  }

  // A flip or a turn key, anywhere in edit: with the tool in hand, on what its "on" says; else on the
  // selection when this frame has one, or this frame and the checked.
  function byKey(spec) {
    const s = live.current.settings;
    const here = store.frames.get(live.current.active);
    const on = s.tool === "transform" ? s.transform.on : here && here.selection ? "selection" : "frame";
    return apply(spec, on);
  }

  // What a free turn turns about, in the frame's pixels, and the box drawn round it: the selection's
  // when the tool works on it and this frame has one, else the frame's.
  function boxOf(f) {
    if (!f) return null;
    const r = settings().on === "selection" && f.selection ? sel.rectOf(f.selection, f.width) : null;
    return r || { x: 0, y: 0, w: f.width, h: f.height };
  }

  // The frame on the canvas as a free turn by `angle` would leave it, for the preview: the picture,
  // its size, and where its corner sits on the frame (dx, dy in the frame's pixels).
  function previewOf(f, angle) {
    const s = settings();
    const smooth = s.pixels === "smooth";
    const spec = turnBy(angle);
    if (s.on === "selection" && f.selection) {
      const clone = { ...f, source: f.source, layers: f.layers.map((l) => ({ ...l, data: l.data.slice() })) };
      const g = geometry(f.width, f.height, spec, "crop", null, centreOf(sel.rectOf(f.selection, f.width)));
      liftAndTurn(clone, rolesOf(clone), f.selection, g, smooth);
      return { data: sel.shown(clone), width: f.width, height: f.height, dx: 0, dy: 0 };
    }
    const g = geometry(f.width, f.height, spec, s.edges);
    return { data: resample(sel.shown(f), 4, g, smooth), width: g.W, height: g.H, dx: -g.ox, dy: -g.oy };
  }

  return { apply, byKey, boxOf, previewOf, bump };
}
