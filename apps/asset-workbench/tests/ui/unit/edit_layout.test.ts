// The set's layer layout (stages/build/edit/model/layout.ts, merge.ts): a layer added, moved, merged
// or removed on every frame held, each one step that undoes and redoes.

import assert from "node:assert/strict";
import { test } from "node:test";
import { HISTORY_CAP, jumpTo, recordSwap, recordTransform } from "../../../src/asset_workbench/ui/static/stages/build/edit/model/history.js";
import { canRemove, defaultLayout, doLayout, freshId, freshName, layoutWire, mergedData, mergeTarget, redoable, slotOf, stepLayout, takeLayout, undoable } from "../../../src/asset_workbench/ui/static/stages/build/edit/model/layout.js";
import type { Frame, Layer, Layout } from "../../../src/asset_workbench/ui/static/stages/build/edit/model/types.js";
import { addLayer, BLUE, bytesOf, drawn, frameAt, GREEN, held, mergeDown, RED, setOf, slot, stroke } from "./edit_frames.js";

const idsOf = ({ layers }: Pick<Frame, "layers"> | Layout): string => layers.map((layer) => layer.id).join(",");
const CLEAR = [0, 0, 0, 0];

test("a layer added, moved and merged changes every frame, a step at a time", () => {
  const set = setOf(2);
  const { layout, frames } = set;
  const [first, second] = [frameAt(set, 0), frameAt(set, 1)];
  assert.equal(idsOf(first), "mask,paint");
  addLayer(set, slot("paint-2"));
  assert.equal(idsOf(second), "mask,paint,paint-2");
  held(first, "paint-2").data.set(BLUE, 0);
  held(first, "paint").data.set(RED, 0);
  doLayout(layout, frames, { type: "move", label: "move", from: 2, to: 1 });
  assert.equal(idsOf(first), "mask,paint-2,paint");

  // The blue layer is now under paint (red): merging paint down lays red over blue.
  mergeDown(set, "paint");
  assert.equal(idsOf(first), "mask,paint-2");
  assert.deepEqual(bytesOf(first, "paint-2").slice(0, 4), RED);

  stepLayout(layout, frames, -1);
  assert.equal(idsOf(first), "mask,paint-2,paint");
  assert.deepEqual(bytesOf(first, "paint").slice(0, 4), RED);
  assert.deepEqual(bytesOf(first, "paint-2").slice(0, 4), BLUE);
  stepLayout(layout, frames, -1);
  stepLayout(layout, frames, -1);
  assert.deepEqual([idsOf(second), layout.active], ["mask,paint", "paint"]);
  stepLayout(layout, frames, 1);
  assert.equal(idsOf(second), "mask,paint,paint-2");
  // What was painted on it before it was taken back is on it again.
  assert.deepEqual(bytesOf(first, "paint-2").slice(0, 4), BLUE);
});

test("a layout's step and a frame's are numbered from one count, so undo knows the later", () => {
  const set = setOf(1);
  addLayer(set, slot("paint-2"));
  const added = undoable(set.layout)?.seq ?? Infinity;
  recordSwap(frameAt(set, 0), "x", () => {});
  assert(frameAt(set, 0).ops[1].seq > added);
});

test("an undone remove or merge lays the layer back where it was, not on top", () => {
  const set = setOf(1);
  const { layout, frames } = set;
  addLayer(set, slot("paint-2"));
  addLayer(set, slot("paint-3"));
  const middle = { ...slotOf(layout, "paint-2") ?? slot("paint-2") };
  doLayout(layout, frames, { type: "remove", label: "delete", slot: middle, at: 2, data: null });
  assert.equal(idsOf(layout), "mask,paint,paint-3");
  // An op's `at` is its layer's place, its `time` when it was done.
  const done = undoable(layout);
  assert.deepEqual([typeof done?.time, done?.type === "remove" && done.at], ["number", 2]);
  stepLayout(layout, frames, -1);
  assert.equal(idsOf(layout), "mask,paint,paint-2,paint-3");

  mergeDown(set, "paint-2");
  assert.equal(idsOf(layout), "mask,paint,paint-3");
  stepLayout(layout, frames, -1);
  assert.equal(idsOf(layout), "mask,paint,paint-2,paint-3");
  assert.equal(idsOf(frameAt(set, 0)), "mask,paint,paint-2,paint-3");
});

test("a merge taken back keeps what was drawn since on other frames", () => {
  const set = setOf(2);
  const { layout, frames } = set;
  addLayer(set, slot("paint-2"));
  const other = frameAt(set, 1);
  stroke(other, "paint", 0, RED);
  stroke(other, "paint-2", 0, BLUE);
  mergeDown(set, "paint-2");
  stroke(other, "paint", 0, GREEN);
  const withStroke = drawn(other);

  stepLayout(layout, frames, -1);
  assert.deepEqual(drawn(other), withStroke);
  jumpTo(other, other.cursor - 1);
  assert.deepEqual([bytesOf(other, "paint"), bytesOf(other, "paint-2")], [[...RED, ...CLEAR], [...BLUE, ...CLEAR]]);
  jumpTo(other, other.cursor + 1);
  assert.deepEqual(drawn(other), withStroke);

  assert(redoable(layout, frames));
  stepLayout(layout, frames, 1);
  assert.deepEqual(drawn(other), withStroke);
  jumpTo(other, other.cursor - 1);
  assert.deepEqual(bytesOf(other, "paint"), [...BLUE, ...CLEAR]);

  // Work on any frame after the merge is taken back leaves nothing to do again.
  stepLayout(layout, frames, -1);
  stroke(frameAt(set, 0), "paint", 1, RED);
  assert.equal(redoable(layout, frames), null);
});

test("a merge taken back keeps a frame turned since as it looks", () => {
  const set = setOf(2);
  addLayer(set, slot("paint-2"));
  const other = frameAt(set, 1);
  stroke(other, "paint", 0, RED);
  stroke(other, "paint-2", 0, BLUE);
  const apart = [bytesOf(other, "paint"), bytesOf(other, "paint-2")];
  mergeDown(set, "paint-2");
  recordTransform(other, "flip", 3, (frame) => {
    const { data } = held(frame, "paint");
    held(frame, "paint").data = new Uint8ClampedArray([...data.slice(4), ...data.slice(0, 4)]);
  });
  const flipped = drawn(other);
  stepLayout(set.layout, set.frames, -1);
  assert.deepEqual(drawn(other), flipped);
  jumpTo(other, other.cursor - 1);
  assert.deepEqual([bytesOf(other, "paint"), bytesOf(other, "paint-2")], apart);
});

test("a layer's name, visibility and opacity change on every frame and come back", () => {
  const set = setOf(2);
  const { layout, frames } = set;
  doLayout(layout, frames, { type: "props", label: "fade", id: "paint", before: { opacity: 1 }, after: { opacity: 0.25 } });
  assert.deepEqual([0, 1].map((index) => held(frameAt(set, index), "paint").opacity), [0.25, 0.25]);
  stepLayout(layout, frames, -1);
  assert.equal(held(frameAt(set, 1), "paint").opacity, 1);
});

test("the layer in hand taken away hands over to the topmost paint", () => {
  const set = setOf(1);
  const { layout, frames } = set;
  addLayer(set, slot("paint-2"));
  layout.active = "paint-2";
  doLayout(layout, frames, { type: "remove", label: "delete", slot: slot("paint-2"), at: 2, data: null });
  assert.deepEqual([layout.active, frameAt(set, 0).active], ["paint", "paint"]);
});

test("the layout's steps stop at the cap", () => {
  const set = setOf(1);
  for (let step = 0; step < HISTORY_CAP + 5; step++) doLayout(set.layout, set.frames, { type: "props", label: "x", id: "paint", before: {}, after: {} });
  assert.deepEqual([set.layout.ops.length, set.layout.cursor], [HISTORY_CAP, HISTORY_CAP]);
});

test("a set keeps one mask and one paint layer, and merges only two shown of one kind", () => {
  const { layout, frames } = setOf(0);
  assert.deepEqual([canRemove(layout, "mask"), canRemove(layout, "paint"), canRemove(layout, "gone")], [false, false, false]);
  assert.equal(mergeTarget(layout, "paint"), null); // over a mask
  assert.equal(mergeTarget(layout, "mask"), null); // over nothing
  addLayer({ layout, frames }, slot("paint-2"));
  assert.equal(canRemove(layout, "paint"), true);
  assert.equal(mergeTarget(layout, "paint-2")?.id, "paint");
  layout.layers[1].visible = false;
  assert.equal(mergeTarget(layout, "paint-2"), null);
});

test("a new layer's id and name are ones no layer has", () => {
  const { layout, frames } = setOf(0);
  assert.deepEqual([freshId(layout, "pixels"), freshId(layout, "mask"), freshName(layout, "pixels")], ["paint-2", "mask-2", "layer 1"]);
  addLayer({ layout, frames }, { ...slot("paint-2"), name: "layer 1" });
  assert.deepEqual([freshId(layout, "pixels"), freshName(layout, "pixels")], ["paint-3", "layer 2"]);
});

test("a kept layout reads back as it was sent, and one that does not read changes nothing", () => {
  const { layout, frames } = setOf(0);
  addLayer({ layout, frames }, { ...slot("paint-2"), visible: false, opacity: 0 });
  layout.active = "paint-2";
  const again = defaultLayout();
  takeLayout(again, layoutWire(layout));
  assert.deepEqual([again.layers, again.active, again.cursor], [layout.layers, "paint-2", 0]);
  for (const unread of [null, undefined, { layers: [], active: null }]) takeLayout(again, unread);
  assert.equal(idsOf(again), "mask,paint,paint-2");
  takeLayout(again, { ...layoutWire(layout), active: "gone" });
  assert.equal(again.active, "paint-2");
});

test("two masks merge by the upper one's opacity", () => {
  const mask = (value: number, opacity: number): Layer => ({ id: "m", kind: "mask", data: new Uint8ClampedArray([value]), visible: true, opacity });
  assert.deepEqual([1, 0.5, 0].map((opacity) => mergedData(mask(200, opacity), mask(100, 1))[0]), [200, 150, 100]);
});
