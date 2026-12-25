// Flips and turns of a frame (stages/build/edit/model/transform.ts): whole pixels moved without
// loss, the size a turn takes, resampling, and the anchors that follow.

import assert from "node:assert/strict";
import { test } from "node:test";
import { recordTransform, stepGroup } from "../../../src/asset_workbench/ui/static/stages/build/edit/model/history.js";
import { geometry, mapEntry, moveMask, ownSize, resample, SPECS, transformFrame, turnBy } from "../../../src/asset_workbench/ui/static/stages/build/edit/model/transform.js";
import type { Spec } from "../../../src/asset_workbench/ui/static/stages/build/edit/model/transform.js";
import type { Frame } from "../../../src/asset_workbench/ui/static/stages/build/edit/model/types.js";
import { BLUE, noise, noisyFrame, RED } from "./edit_frames.js";

const [W, H] = [5, 3];
const noisy = (seed = 11): Frame => noisyFrame(W, H, noise(seed));
const state = (frame: Frame) => [frame.width, frame.height, Array.from(frame.source), ...frame.layers.map((layer) => Array.from(layer.data))];
const turn = (frame: Frame, spec: Spec, isSmooth = false): void =>
  transformFrame(frame, geometry(frame.width, frame.height, spec, "grow"), isSmooth);
const pixelAt = (frame: Frame, x: number, y: number): number[] =>
  Array.from(frame.source.slice((y * frame.width + x) * 4, (y * frame.width + x) * 4 + 4));

test("two flips and four quarter turns give the frame back", () => {
  const frame = noisy();
  const start = state(frame);
  for (const flip of [SPECS.flipX, SPECS.flipY]) {
    turn(frame, flip);
    assert.notDeepEqual(state(frame), start);
    turn(frame, flip);
    assert.deepEqual(state(frame), start);
  }
  turn(frame, SPECS.right);
  assert.deepEqual([frame.width, frame.height], [H, W]);
  for (let quarter = 0; quarter < 3; quarter++) turn(frame, SPECS.right, true);
  assert.deepEqual(state(frame), start);
  for (let quarter = 0; quarter < 4; quarter++) turn(frame, SPECS.left);
  assert.deepEqual(state(frame), start);
  turn(frame, SPECS.half);
  turn(frame, turnBy(-180));
  assert.deepEqual(state(frame), start);
});

test("a quarter turn puts each pixel where it belongs", () => {
  const frame = noisy();
  const [corner, far] = [pixelAt(frame, 0, 0), pixelAt(frame, W - 1, H - 1)];
  turn(frame, SPECS.right);
  // Turned right, the top left corner is the top right one, and the bottom right the bottom left.
  assert.deepEqual(pixelAt(frame, frame.width - 1, 0), corner);
  assert.deepEqual(pixelAt(frame, 0, frame.height - 1), far);
});

test("a turned frame grows to hold its corners, by an even number, and never shrinks", () => {
  // 16*cos30 + 8*sin30 = 17.9 wide, 16*sin30 + 8*cos30 = 14.9 tall.
  assert.deepEqual(ownSize(16, 8, turnBy(30), "grow"), { w: 18, h: 16 });
  assert.deepEqual(ownSize(16, 8, turnBy(30), "crop"), { w: 16, h: 8 });
  assert.deepEqual(ownSize(16, 8, turnBy(450), "grow"), { w: 8, h: 16 });
  // Nearly a quarter turn, a wide frame is narrower: it keeps the width it had.
  assert.deepEqual(ownSize(40, 4, turnBy(89), "grow"), { w: 40, h: 42 });
  for (let angle = 1; angle < 360; angle += 7) {
    const { w, h } = ownSize(15, 8, turnBy(angle), "grow");
    assert(w >= 15 && h >= 8 && (w - 15) % 2 === 0 && (h - 8) % 2 === 0, `at ${angle} degrees: ${w} x ${h}`);
  }
});

test("a free turn takes no new colours, and a smooth one never greys an edge", () => {
  const red = new Uint8ClampedArray(8 * 8 * 4);
  for (let y = 2; y < 6; y++) for (let x = 2; x < 6; x++) red.set(RED, (y * 8 + x) * 4);
  const at = geometry(8, 8, turnBy(30), "grow");
  const colours = (data: Uint8ClampedArray): Set<string> =>
    new Set(Array.from({ length: data.length / 4 }, (_, i) => Array.from(data.slice(i * 4, i * 4 + 4)).join()));
  assert.deepEqual([...colours(resample(red, 4, at))].sort(), ["0,0,0,0", RED.join()]);
  const smooth = [...colours(resample(red, 4, at, true))];
  assert(smooth.length > 2);
  assert.deepEqual(smooth.filter((colour) => !/^(255,0,0,\d+|0,0,0,0)$/.test(colour)), []);
});

test("a frame lands in the middle of a larger canvas", () => {
  const frame = noisy();
  const corner = pixelAt(frame, 0, 0);
  transformFrame(frame, geometry(W, H, { flip: null, angle: 0 }, "grow", { w: 9, h: 9 }), false);
  assert.deepEqual([frame.width, frame.height, frame.source.length], [9, 9, 9 * 9 * 4]);
  assert.deepEqual(pixelAt(frame, 2, 3), corner);
  assert.deepEqual(pixelAt(frame, 1, 3), [0, 0, 0, 0]);
});

test("a selection turns about its own middle and stays 0 or 1 a pixel", () => {
  const mask = new Uint8Array(4 * 4);
  mask.set([1, 1], 0); // the first two of the top row
  const at = geometry(4, 4, SPECS.right, "crop", null, { x: 1, y: 1 });
  assert.deepEqual(Array.from(moveMask(mask, at)), [0, 1, 0, 0, 0, 1, ...Array(10).fill(0)]);
});

const MARKS = { pivot: [4, 8], hurtbox: [2, 1, 3, 4], hitbox: { shape: "ellipse" as const, box: [0, 0, 4, 2] }, points: { hand: [15, 0] } };
const on16x8 = (spec: Spec) => geometry(16, 8, spec, "grow");

test("the anchors follow a flip and a quarter turn, each box its own shape", () => {
  const across = mapEntry(MARKS, on16x8(SPECS.flipX));
  assert.deepEqual(across, { pivot: [12, 8], hurtbox: [11, 1, 3, 4], hitbox: { shape: "ellipse", box: [12, 0, 4, 2] }, points: { hand: [1, 0] } });
  assert.deepEqual(mapEntry(across, on16x8(SPECS.flipX)), MARKS);
  // Turned right, a 16x8 frame is 8x16: (x, y) goes to (8 - y, x).
  assert.deepEqual(mapEntry(MARKS, on16x8(SPECS.right)),
    { pivot: [0, 4], hurtbox: [3, 2, 4, 3], hitbox: { shape: "ellipse", box: [6, 0, 2, 4] }, points: { hand: [8, 15] } });
});

test("a free turn makes a box the polygon of its outline", () => {
  const { hurtbox } = mapEntry(MARKS, on16x8(turnBy(30)));
  assert(hurtbox && !Array.isArray(hurtbox) && hurtbox.shape === "polygon");
  assert.equal(hurtbox.points.length, 4);
});

test("undo restores a turn, and a grouped step comes back on every frame", () => {
  const frames = [noisy(11), noisy(12)];
  const starts = frames.map(state);
  for (const frame of frames) recordTransform(frame, "turn", 7, (now) => turn(now, SPECS.right));
  const turned = frames.map(state);
  assert.deepEqual([frames[1].width, frames[1].height], [H, W]);
  assert.equal(stepGroup(frames, 7, -1).moved.length, 2);
  assert.deepEqual(frames.map(state), starts);
  assert.equal(stepGroup(frames, 7, 1).moved.length, 2);
  assert.deepEqual(frames.map(state), turned);
  assert.deepEqual(frames[0].ops.map((op) => op.type), ["open", "transform"]);
});

test("a one-pixel frame turns to itself", () => {
  const frame = noisyFrame(1, 1, noise(3));
  frame.source.set(BLUE);
  for (const spec of Object.values(SPECS)) turn(frame, spec);
  assert.deepEqual([frame.width, frame.height, ...frame.source], [1, 1, ...BLUE]);
});
