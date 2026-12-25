// A frame's history (stages/build/edit/model/history.ts): any layer's change undone and redone, the
// oldest steps dropped, and a step on several frames taken as one.

import assert from "node:assert/strict";
import { test } from "node:test";
import { canRedo, canUndo, HISTORY_CAP, jumpTo, layersNow, recordPatch, recordSwap, recordTransform, stepGroup } from "../../../src/asset_workbench/ui/static/stages/build/edit/model/history.js";
import { setSource } from "../../../src/asset_workbench/ui/static/stages/build/edit/model/layers.js";
import type { Frame } from "../../../src/asset_workbench/ui/static/stages/build/edit/model/types.js";
import { BLUE, drawn, frameAt, held, noise, noisyFrame, RED, setOf, stroke } from "./edit_frames.js";

test("a patch and a swap undo and redo any layer", () => {
  const frame = noisyFrame(7, 5, noise(7), 3);
  const start = drawn(frame);
  const before = layersNow(frame, ["paint"]);
  held(frame, "paint").data.fill(255, 0, 8);
  recordPatch(frame, "paint", ["paint"], { x: 0, y: 0, w: 2, h: 1 }, before);
  const painted = drawn(frame);
  assert.notDeepEqual(painted, start);
  recordSwap(frame, "reset", (now) => setSource(now, new Uint8ClampedArray(7 * 5 * 4), null));
  const swapped = drawn(frame);
  assert.deepEqual(frame.ops.map((op) => op.type), ["open", "patch", "swap"]);

  jumpTo(frame, 2);
  assert.deepEqual(drawn(frame), painted);
  jumpTo(frame, 1);
  assert.deepEqual(drawn(frame), start);
  jumpTo(frame, 3);
  assert.deepEqual(drawn(frame), swapped);
});

test("a jump past either end stops there", () => {
  const frame = frameAt(setOf(1), 0);
  stroke(frame, "paint", 0, RED);
  jumpTo(frame, -5);
  assert.deepEqual([frame.cursor, canUndo(frame), canRedo(frame)], [1, false, true]);
  jumpTo(frame, 99);
  assert.deepEqual([frame.cursor, canUndo(frame), canRedo(frame)], [2, true, false]);
});

test("a step after an undo drops what could be redone", () => {
  const frame = frameAt(setOf(1), 0);
  stroke(frame, "paint", 0, RED);
  stroke(frame, "paint", 1, RED);
  jumpTo(frame, 2);
  stroke(frame, "paint", 1, BLUE);
  assert.equal(frame.ops.length, 3);
  assert.equal(canRedo(frame), false);
  assert.deepEqual(Array.from(held(frame, "paint").data), [...RED, ...BLUE]);
});

test("the oldest steps go past the cap, and undo stops where they did", () => {
  const frame = frameAt(setOf(1), 0);
  for (let step = 1; step <= HISTORY_CAP + 3; step++) stroke(frame, "paint", 0, [step, 0, 0, 255]);
  assert.equal(frame.ops.length, HISTORY_CAP + 1);
  assert.equal(frame.ops[0].type, "open");
  jumpTo(frame, 1);
  assert.equal(held(frame, "paint").data[0], 3);
});

test("a step that changed the size undoes the size too, and drops a selection made at the other", () => {
  const frame = frameAt(setOf(1), 0);
  const sides: string[] = [];
  recordTransform(frame, "grown", 1, grown, (_, side) => sides.push(side));
  Object.assign(frame, { selection: new Uint8Array(4), selectionCount: 1, selectionPath: "M0 0" });
  jumpTo(frame, 1);
  assert.deepEqual([frame.width, frame.height, frame.source.length], [2, 1, 8]);
  assert.deepEqual([frame.selection, frame.selectionCount], [null, 0]);
  jumpTo(frame, 2);
  assert.deepEqual([frame.width, frame.height, frame.source.length], [2, 2, 16]);
  assert.deepEqual(sides, ["before", "after"]);
});

// The frame twice as tall, clear.
function grown(frame: Frame): void {
  frame.height = 2;
  frame.source = new Uint8ClampedArray(16);
  for (const layer of frame.layers) layer.data = new Uint8ClampedArray(layer.data.length * 2);
}

function flipped(frame: Frame): void {
  frame.source = new Uint8ClampedArray([1, 1, 1, 255, 2, 2, 2, 255]);
}

test("a step on several frames is undone only where nothing came after", () => {
  const set = setOf(2);
  const [one, two] = [frameAt(set, 0), frameAt(set, 1)];
  for (const frame of [one, two]) recordTransform(frame, "flip", 5, flipped);
  stroke(two, "paint", 0, RED);
  const looked = drawn(two);

  const first = stepGroup([one, two], 5, -1);
  assert.deepEqual([first.moved, first.kept].map((some) => some.map((frame) => frame.index)), [[0], [1]]);
  assert.deepEqual(drawn(two), looked);
  assert.equal(one.source[0], 9);

  jumpTo(two, two.cursor - 1);
  assert.deepEqual(stepGroup([one, two], 5, -1).moved.map((frame) => frame.index), [1]);
  assert.equal(stepGroup([one, two], 5, 1).moved.length, 2);
});

test("a step that changed the size is undone on every frame or none", () => {
  const set = setOf(2);
  const [one, two] = [frameAt(set, 0), frameAt(set, 1)];
  for (const frame of [one, two]) recordTransform(frame, "grown", 6, grown);
  stroke(two, "paint", 0, RED);
  const step = stepGroup([one, two], 6, -1);
  assert.deepEqual([step.moved.length, step.kept.length, one.height, two.height], [0, 1, 2, 2]);
});
