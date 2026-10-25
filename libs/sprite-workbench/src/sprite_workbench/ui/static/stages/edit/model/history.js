"use strict";

// A frame's history: the ops that got it where it is and a cursor into them, capped. An op is a
// record { type, label, ... } that its type in OPS knows how to undo and redo; the two there are
// cover every change a tool or an action makes:
//
//   patch   a rect of some layers, before and after (`layers`: id -> slice): a stroke, a pencil
//           line, an action on the selection
//   swap    the whole source and every layer, before and after: a key, a reset, kept work laid on
//
// A new op type is an entry in OPS with apply(frame, op, side), side "before" or "after".

import { sliceRect, writeRect } from "../pixels.js";
import { KINDS, layerOf } from "./layers.js";

export const HISTORY_CAP = 40;

// One count for every op, a frame's and the set's layout's (model/layout.js), so undo can tell
// which came last.
let SEQ = 0;
export const nextSeq = () => ++SEQ;

export const OPS = {
  patch: {
    apply(frame, op, side) {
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
      restore(frame, op[side]);
    },
  },
};

export function registerOp(type, op) {
  OPS[type] = op;
}

export function startHistory(frame) {
  frame.ops = [{ type: "open", label: "open frame", seq: 0 }];
  frame.cursor = 1;
}

export function push(frame, op) {
  op.seq = nextSeq();
  frame.ops.length = frame.cursor;
  frame.ops.push(op);
  if (frame.ops.length > HISTORY_CAP + 1) frame.ops.splice(1, frame.ops.length - HISTORY_CAP - 1);
  frame.cursor = frame.ops.length;
}

// Move the cursor to `cursor` (1 = just opened), undoing or redoing on the way.
export function jumpTo(frame, cursor) {
  cursor = Math.max(1, Math.min(frame.ops.length, cursor));
  while (frame.cursor > cursor) {
    const op = frame.ops[--frame.cursor];
    OPS[op.type].apply(frame, op, "before");
  }
  while (frame.cursor < cursor) {
    const op = frame.ops[frame.cursor++];
    OPS[op.type].apply(frame, op, "after");
  }
}

export const canUndo = (frame) => !!frame && frame.cursor > 1;
export const canRedo = (frame) => !!frame && frame.cursor < frame.ops.length;

// The layers `ids` over `rect` as they were (`before`: id -> the whole layer when the change began)
// and as they are now, recorded as one step called `label`.
export function recordPatch(frame, label, ids, rect, before) {
  const layers = {};
  for (const id of ids) {
    const layer = layerOf(frame, id);
    const channels = KINDS[layer.kind].channels;
    layers[id] = {
      before: sliceRect(before[id], frame.width, rect, channels),
      after: sliceRect(layer.data, frame.width, rect, channels),
    };
  }
  push(frame, { type: "patch", label, rect, layers });
}

// Every layer's data as it is, by id, for a change that will record a patch when it ends.
export function layersNow(frame, ids = frame.layers.map((layer) => layer.id)) {
  const out = {};
  for (const id of ids) out[id] = layerOf(frame, id).data.slice();
  return out;
}

// The whole frame, for a swap.
export function snapshot(frame) {
  return { source: frame.source.slice(), sourceOp: frame.sourceOp, layers: layersNow(frame) };
}

// A layer the frame did not have then (the layout gained it since) starts as its kind starts.
function restore(frame, state) {
  frame.source = state.source.slice();
  frame.sourceOp = state.sourceOp;
  for (const layer of frame.layers) {
    const was = state.layers[layer.id];
    layer.data = was ? was.slice() : KINDS[layer.kind].initial(frame);
  }
}

// `change(frame)` replaces the source or the layers wholesale; recorded as one step.
export function recordSwap(frame, label, change) {
  const before = snapshot(frame);
  change(frame);
  push(frame, { type: "swap", label, before, after: snapshot(frame) });
}
