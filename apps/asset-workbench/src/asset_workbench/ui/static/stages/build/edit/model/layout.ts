// The set's layer layout: which layers every frame of the set has, bottom first, their names, and
// whether each is shown and how opaque. What is painted on a layer is each frame's own (its
// `layers`, model/layers.ts); the layout is the set's, so adding "shadow" once gives every frame
// one. The server keeps it beside the work and lays each frame out by it (layers.py conform).
//
//   layout  { layers: [{ id, kind, name, visible, opacity }], active, ops, cursor, version, kept }
//
// A change to the layout is an op on the layout's own history (LAYOUT_OPS), numbered from the same
// count as a frame's ops (history.ts nextSeq), so undo takes back whichever came last.

import { KINDS, layerOf, makeLayer } from "./layers.js";
import { HISTORY_CAP, nextSeq } from "./history.js";
import { unmerged } from "./merge.js";
import type { Frame, HeldFrames, Layer, LayerKindName, Layout, LayoutOp, NewLayoutOp, Pixels, Side, Slot } from "./types.js";

// How long a layer's name may be, in edit and in compose: compose.py's and edit.py's MAX_NAME.
export const LAYER_NAME_MAX = 40;
export const MAX_LAYERS = 16;

// The layout every set starts with: the stack the page has always kept.
export function defaultLayout(): Layout {
  return {
    layers: [
      { id: "mask", kind: "mask", name: "cut", visible: true, opacity: 1 },
      { id: "paint", kind: "pixels", name: "paint", visible: true, opacity: 1 },
    ],
    active: "paint",
    ops: [],
    cursor: 0,
    version: 0,
    kept: 0,
  };
}

// The layout as the server keeps it (EditLayout).
export function layoutWire(layout: Layout): Schema<"EditLayout"> {
  return {
    // The layout holds only the kinds KINDS knows, which are the server's two.
    layers: layout.layers.map(({ id, kind, name, visible, opacity }) => ({ id, kind, name, visible, opacity })),
    active: layout.active,
  };
}

// A kept layout laid over `layout` (its history starts again); one that does not read is left.
export function takeLayout(layout: Layout, kept: Schema<"EditLayout"> | null | undefined): void {
  if (!kept || !Array.isArray(kept.layers) || !kept.layers.length) return;
  layout.layers = kept.layers
    .filter((l) => KINDS[l.kind])
    .map((l) => ({ id: l.id, kind: l.kind, name: l.name || l.id, visible: l.visible !== false, opacity: l.opacity ?? 1 }));
  layout.active = layout.layers.some((l) => l.id === kept.active) ? kept.active ?? null : fallbackActive(layout);
  layout.ops = [];
  layout.cursor = 0;
}

export const slotOf = (layout: Layout, id: string | null): Slot | null => layout.layers.find((l) => l.id === id) || null;

function fallbackActive(layout: Layout): string | null {
  for (let k = layout.layers.length - 1; k >= 0; k--) if (layout.layers[k].kind === "pixels") return layout.layers[k].id;
  return layout.layers.length ? layout.layers[layout.layers.length - 1].id : null;
}

// A frame's layers laid out as the set's: the layout's order, names, visibility and opacity, a
// layer it has no slot for left out, a slot it has no layer for started as its kind starts.
export function conform(frame: Frame, layout: Layout): void {
  const held = new Map(frame.layers.map((l) => [l.id, l]));
  frame.layers = layout.layers.map((slot) => {
    let layer = held.get(slot.id);
    if (!layer || layer.kind !== slot.kind) layer = makeLayer(frame, slot.id, slot.kind);
    layer.visible = slot.visible;
    layer.opacity = slot.opacity;
    return layer;
  });
  frame.active = layout.active;
}

// An id no layer of the layout has, from a kind's word: "paint-2", "mask-3".
export function freshId(layout: Layout, kind: LayerKindName): string {
  const stem = kind === "mask" ? "mask" : "paint";
  for (let n = 2; ; n++) if (!slotOf(layout, `${stem}-${n}`)) return `${stem}-${n}`;
}

export function freshName(layout: Layout, kind: LayerKindName): string {
  const stem = kind === "mask" ? "mask" : "layer";
  const names = new Set(layout.layers.map((l) => l.name));
  for (let n = 1; ; n++) if (!names.has(`${stem} ${n}`)) return `${stem} ${n}`;
}

// Whether the layer can go: a set keeps one mask and one pixels layer at least, which the tools'
// roles need (model/layers.ts ROLES).
export function canRemove(layout: Layout, id: string): boolean {
  const slot = slotOf(layout, id);
  return !!slot && layout.layers.filter((l) => l.kind === slot.kind).length > 1;
}

// The layer under `id`, when the two can be merged: the same kind, both shown.
export function mergeTarget(layout: Layout, id: string): Slot | null {
  const k = layout.layers.findIndex((l) => l.id === id);
  if (k < 1) return null;
  const upper = layout.layers[k];
  const lower = layout.layers[k - 1];
  return upper.kind === lower.kind && upper.visible && lower.visible ? lower : null;
}

// ---- ops ---------------------------------------------------------------

// Each op type does and undoes itself on the layout and the frames held (`frames`, a Map by index);
// `data` in an op is per frame index, the pixels a layer had or gets. Each entry is handed only ops
// of its own type (LAYOUT_OPS is looked up by `op.type`).
//
//   add      a layer `slot` at `at`, with `data` where it starts with pixels (a duplicate)
//   remove   the same, the other way round
//   props    `id`'s name, visible or opacity, `before` and `after`
//   move     the layer at `from` to `to`
//   merge    `upper` (at `at`) laid onto `lower`: `data` holds each frame's upper, lower before, lower after
type LayoutOpType = { apply: (layout: Layout, frames: HeldFrames, op: LayoutOp, side: Side) => void };

export const LAYOUT_OPS: Record<string, LayoutOpType> = {
  add: {
    apply(layout, frames, op, side) {
      if (op.type !== "add") return;
      if (side === "after") { insert(layout, frames, op); return; }
      // What was painted on it since comes back with it.
      op.data = layerCopies(frames, op.slot.id);
      take(layout, frames, op.slot.id);
    },
  },
  remove: {
    apply(layout, frames, op, side) {
      if (op.type !== "remove") return;
      if (side === "after") take(layout, frames, op.slot.id);
      else insert(layout, frames, op);
    },
  },
  props: {
    apply(layout, frames, op, side) {
      if (op.type !== "props") return;
      Object.assign(slotOf(layout, op.id)!, op[side]); // a props op names a layer the layout has then
      frames.forEach((f) => conform(f, layout));
    },
  },
  move: {
    apply(layout, frames, op, side) {
      if (op.type !== "move") return;
      const [from, to] = side === "after" ? [op.from, op.to] : [op.to, op.from];
      const [slot] = layout.layers.splice(from, 1);
      layout.layers.splice(to, 0, slot);
      frames.forEach((f) => conform(f, layout));
    },
  },
  merge: {
    apply(layout, frames, op, side) {
      if (op.type === "merge") applyMerge(layout, frames, op, side);
    },
  },
};

function applyMerge(layout: Layout, frames: HeldFrames, op: Extract<LayoutOp, { type: "merge" }>, side: Side): void {
  if (side === "after") {
    // Done again: each frame's steps of the merged layer as they were, then its two layers as they are.
    op.restore?.forEach((put) => put());
    op.restore = undefined;
    const merged = new Map([...frames].filter(([index]) => op.data.has(index))
      .map(([, f]) => [f, mergedData(f, layerOf(f, op.upper.id)!, layerOf(f, op.lower)!)])); // both are in the layout until the take below
    take(layout, frames, op.upper.id);
    merged.forEach((data, f) => { layerOf(f, op.lower)!.data = data; }); // the lower layer stays in the layout
    return;
  }
  const pairs = new Map([...frames].filter(([index]) => op.data.has(index)).map(([index, f]) => [index, unmerged(f, op, op.data.get(index)!)])); // just filtered
  insert(layout, frames, { slot: op.upper, at: op.at, data: new Map([...pairs].map(([index, pair]) => [index, pair.upper])) });
  pairs.forEach((pair, index) => { layerOf(frames.get(index)!, op.lower)!.data = pair.lower; }); // a frame held, on the layer that stayed
  op.restore = [...pairs.values()].map((pair) => pair.restore);
}

// Each frame's pixels on the layer `id`, by index.
export function layerCopies(frames: HeldFrames, id: string): Map<number, Pixels> {
  const data = new Map<number, Pixels>();
  frames.forEach((f, index) => { const layer = layerOf(f, id); if (layer) data.set(index, layer.data.slice()); });
  return data;
}

type Inserted = { slot: Slot; at: number; data: Map<number, Pixels> | null };

function insert(layout: Layout, frames: HeldFrames, { slot, at, data }: Inserted): void {
  layout.layers.splice(at, 0, { ...slot });
  frames.forEach((f, index) => {
    conform(f, layout);
    const pixels = data && data.get(index);
    if (pixels) layerOf(f, slot.id)!.data = pixels.slice(); // conform just gave the frame the slot's layer
  });
}

function take(layout: Layout, frames: HeldFrames, id: string): void {
  layout.layers = layout.layers.filter((l) => l.id !== id);
  if (layout.active === id) layout.active = fallbackActive(layout);
  frames.forEach((f) => conform(f, layout));
}

// Do `op` and keep it on the layout's history, capped like a frame's.
export function doLayout(layout: Layout, frames: HeldFrames, op: NewLayoutOp): void {
  const stamped: LayoutOp = Object.assign(op, { seq: nextSeq(), time: Date.now() });
  LAYOUT_OPS[stamped.type].apply(layout, frames, stamped, "after");
  layout.ops.length = layout.cursor;
  layout.ops.push(stamped);
  if (layout.ops.length > HISTORY_CAP) layout.ops.splice(0, layout.ops.length - HISTORY_CAP);
  layout.cursor = layout.ops.length;
  layout.version++;
}

// The op undo would take back, and the one redo would do again, or null.
export const undoable = (layout: Layout): LayoutOp | null => (layout.cursor > 0 ? layout.ops[layout.cursor - 1] : null);
// None to do again once a frame was worked on after it was taken back, as with a frame's own steps.
export function redoable(layout: Layout, frames: HeldFrames): LayoutOp | null {
  const op = layout.ops[layout.cursor];
  if (!op) return null;
  const isWorkedOn = [...frames.values()].some((f) => f.ops[f.ops.length - 1].seq > (op.undoneAt ?? Infinity));
  return isWorkedOn ? null : op;
}

export function stepLayout(layout: Layout, frames: HeldFrames, dir: number): void {
  if (dir < 0) {
    const op = layout.ops[--layout.cursor];
    LAYOUT_OPS[op.type].apply(layout, frames, op, "before");
    op.undoneAt = nextSeq();
  } else {
    const op = layout.ops[layout.cursor++];
    LAYOUT_OPS[op.type].apply(layout, frames, op, "after");
  }
  if (!slotOf(layout, layout.active)) layout.active = fallbackActive(layout);
  frames.forEach((f) => (f.active = layout.active));
  layout.version++;
}

// `upper` laid onto `lower` on one frame, as the composite would draw the two: a new lower.
export function mergedData(frame: Frame, upper: Layer, lower: Layer): Pixels {
  const out = lower.data.slice();
  const o = upper.opacity;
  if (upper.kind === "mask") {
    for (let i = 0; i < out.length; i++) out[i] = out[i] + (upper.data[i] - out[i]) * o;
    return out;
  }
  const px = [0, 0, 0, 0];
  for (let i = 0, j = 0; j < out.length; i++, j += 4) {
    px[0] = out[j];
    px[1] = out[j + 1];
    px[2] = out[j + 2];
    px[3] = out[j + 3];
    KINDS.pixels.over(px, upper, i, j, o);
    out[j] = px[0];
    out[j + 1] = px[1];
    out[j + 2] = px[2];
    out[j + 3] = px[3];
  }
  return out;
}
