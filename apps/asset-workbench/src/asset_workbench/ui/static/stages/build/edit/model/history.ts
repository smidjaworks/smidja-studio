// A frame's history: the ops that got it where it is and a cursor into them, capped. An op is a
// record { type, label, ... } that its type in OPS knows how to undo and redo; the three there
// cover every change a tool or an action makes:
//
//   patch      a rect of some layers, before and after (`layers`: id -> slice): a stroke, a pencil
//              line, an action on the selection
//   swap       the whole source and every layer, before and after: a key, a reset, kept work laid on
//   transform  a swap that may change the frame's size (a flip, a turn, a canvas grown), with
//              `also(frame, side)` for what goes with it (the anchors, the selection); one action
//              on several frames shares a `group`, which undo and redo take as one step (stepGroup)
//
// A new op type is an entry in OPS with apply(frame, op, side), side "before" or "after".

import { sliceRect, writeRect } from "../pixels.js";
import { KINDS, layerOf } from "./layers.js";
import type { Frame, FrameOp, NewOp, Pixels, Rect, Side, Snapshot } from "./types.js";
import { clamp } from "../../../../lib/format.js";
import { t } from "../../../../lib/i18n.js";

export const HISTORY_CAP = 40;

// One count for every op, a frame's and the set's layout's (model/layout.ts), so undo can tell
// which came last.
let SEQ = 0;
export const nextSeq = (): number => ++SEQ;

// An op type: how it is undone ("before") and done again ("after") on the frame. Each entry is
// handed only ops of its own type (OPS is looked up by `op.type`).
export type OpType = { apply: (frame: Frame, op: FrameOp, side: Side) => void };

export const OPS: Record<string, OpType> = {
  patch: {
    apply(frame, op, side) {
      if (op.type !== "patch") return;
      for (const [id, slices] of Object.entries(op.layers)) {
        // A layer the set's layout has taken away since: its pixels went with it.
        const layer = layerOf(frame, id);
        if (!layer) continue;
        writeRect(layer.data, frame.width, op.rect, slices[side], KINDS[layer.kind].channels);
      }
    },
  },
  swap: {
    apply(frame, op, side) {
      if (op.type === "swap") restore(frame, op[side]);
    },
  },
  transform: {
    apply(frame, op, side) {
      if (op.type !== "transform") return;
      restore(frame, op[side]);
      if (op.also) op.also(frame, side);
    },
  },
};

export function startHistory(frame: Frame): void {
  frame.ops = [{ type: "open", label: t("open frame"), seq: 0, at: Date.now() }];
  frame.cursor = 1;
}

export function push(frame: Frame, op: NewOp): void {
  const stamped: FrameOp = Object.assign(op, { seq: nextSeq(), at: Date.now() });
  frame.ops.length = frame.cursor;
  frame.ops.push(stamped);
  if (frame.ops.length > HISTORY_CAP + 1) frame.ops.splice(1, frame.ops.length - HISTORY_CAP - 1);
  frame.cursor = frame.ops.length;
}

// Move the cursor to `cursor` (1 = just opened), undoing or redoing on the way.
export function jumpTo(frame: Frame, cursor: number): void {
  cursor = clamp(cursor, 1, frame.ops.length);
  while (frame.cursor > cursor) {
    const op = frame.ops[--frame.cursor];
    OPS[op.type].apply(frame, op, "before");
  }
  while (frame.cursor < cursor) {
    const op = frame.ops[frame.cursor++];
    OPS[op.type].apply(frame, op, "after");
  }
}

export const canUndo = (frame: Frame | null | undefined): boolean => !!frame && frame.cursor > 1;
export const canRedo = (frame: Frame | null | undefined): boolean => !!frame && frame.cursor < frame.ops.length;

// The layers `ids` over `rect` as they were (`before`: id -> the whole layer when the change began)
// and as they are now, recorded as one step called `label`.
export function recordPatch(frame: Frame, label: string, ids: string[], rect: Rect, before: Record<string, Pixels>): void {
  const layers: Record<string, { before: Pixels; after: Pixels }> = {};
  for (const id of ids) {
    const layer = layerOf(frame, id)!; // `ids` are the frame's layers, read when the change began
    const channels = KINDS[layer.kind].channels;
    layers[id] = {
      before: sliceRect(before[id], frame.width, rect, channels),
      after: sliceRect(layer.data, frame.width, rect, channels),
    };
  }
  push(frame, { type: "patch", label, rect, layers });
}

// Every layer's data as it is, by id, for a change that will record a patch when it ends.
export function layersNow(frame: Frame, ids: string[] = frame.layers.map((layer) => layer.id)): Record<string, Pixels> {
  const out: Record<string, Pixels> = {};
  for (const id of ids) out[id] = layerOf(frame, id)!.data.slice(); // `ids` are the frame's own layers
  return out;
}

// The whole frame, for a swap: its size too, which a transform changes.
export function snapshot(frame: Frame): Snapshot {
  return { width: frame.width, height: frame.height, source: frame.source.slice(), sourceOp: frame.sourceOp, layers: layersNow(frame) };
}

// A layer the frame did not have then (the layout gained it since) starts as its kind starts. A
// size that changes drops a selection made at the other size.
function restore(frame: Frame, state: Snapshot): void {
  if (state.width && (state.width !== frame.width || state.height !== frame.height)) {
    frame.width = state.width;
    frame.height = state.height;
    if (frame.selection) Object.assign(frame, { selection: null, selectionCount: 0, selectionPath: "" });
  }
  frame.source = state.source.slice();
  frame.sourceOp = state.sourceOp;
  for (const layer of frame.layers) {
    const was = state.layers[layer.id];
    layer.data = was ? was.slice() : KINDS[layer.kind].initial(frame);
  }
}

// `change(frame)` replaces the source or the layers wholesale; recorded as one step. `bare` says the
// step leaves the frame as it was opened from, with no hand work on it.
export function recordSwap(frame: Frame, label: string, change: (frame: Frame) => void, bare = false): void {
  const before = snapshot(frame);
  change(frame);
  push(frame, { type: "swap", label, before, after: snapshot(frame), bare });
}

// `change(frame)` turns, flips or regrows the frame; recorded as one step of `group`, with `also`.
export function recordTransform(
  frame: Frame, label: string, group: number, change: (frame: Frame) => void,
  also: ((frame: Frame, side: Side) => void) | null = null,
): void {
  const before = snapshot(frame);
  change(frame);
  push(frame, { type: "transform", label, group, before, after: snapshot(frame), also });
}

// Whether the step changed its frame's size.
const isResizing = (op: FrameOp): boolean =>
  op.type === "transform" && (op.before.width !== op.after.width || op.before.height !== op.after.height);

export type GroupStep = { moved: Frame[]; kept: Frame[] };

// Undo (dir -1) or redo (+1) the step `group` on every frame in `frames` that has it, as one: each
// goes to just before the step or just after it. A frame worked on since keeps the step with the
// work laid over it (`kept`), to be undone there; a step that changed the size then moves none,
// since a set's frames are of one size.
export function stepGroup(frames: Frame[], group: number, dir: number): GroupStep {
  const held = frames.map((frame) => ({ frame, k: frame.ops.findIndex((op) => op.group === group) }))
    .filter(({ frame, k }) => k >= 0 && (dir < 0 ? frame.cursor > k : frame.cursor <= k));
  const isKept = ({ frame, k }: { frame: Frame; k: number }) => dir < 0 && frame.cursor > k + 1;
  const kept = held.filter(isKept).map(({ frame }) => frame);
  if (kept.length && held.some(({ frame, k }) => isResizing(frame.ops[k]))) return { moved: [], kept };
  const moving = held.filter((one) => !isKept(one));
  for (const { frame, k } of moving) jumpTo(frame, dir < 0 ? k : k + 1);
  return { moved: moving.map(({ frame }) => frame), kept };
}
