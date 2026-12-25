// The layer stack of a frame (stages/build/edit/model/layers.ts): what it draws, what a new source
// does to it, which layer a tool works on.

import assert from "node:assert/strict";
import { test } from "node:test";
import { composite, layerFor, makeLayer, setSource, workOf } from "../../../src/asset_workbench/ui/static/stages/build/edit/model/layers.js";
import { bytesOf, drawn, held, noise, noisyFrame, openedFrame, RED } from "./edit_frames.js";

const noisy = () => noisyFrame(7, 5, noise(7), 3);

test("the stack composites as the fixed base, mask and paint always did", () => {
  const frame = noisy();
  const [base, mask, paint] = [frame.source, held(frame, "mask").data, held(frame, "paint").data];
  // The formula pixels.ts used before the stack, for every pixel.
  const wanted = new Uint8ClampedArray(base.length);
  for (let i = 0; i < mask.length; i++) {
    const j = i * 4;
    const over = paint[j + 3] / 255;
    if (over === 0) { wanted.set([base[j], base[j + 1], base[j + 2], mask[i]], j); continue; }
    const under = (mask[i] / 255) * (1 - over);
    const both = over + under;
    wanted.set([...[0, 1, 2].map((c) => (paint[j + c] * over + base[j + c] * under) / both), both * 255], j);
  }
  assert.deepEqual(drawn(frame), Array.from(wanted));
});

test("a hidden layer counts for nothing and a faded one for part", () => {
  const frame = noisy();
  const all = drawn(frame);
  held(frame, "paint").visible = false;
  assert.notDeepEqual(drawn(frame), all);
  held(frame, "mask").visible = false;
  assert.deepEqual(drawn(frame), Array.from(frame.source));

  held(frame, "mask").visible = true;
  held(frame, "mask").opacity = 0.5;
  const [alpha, kept] = [frame.source[3], held(frame, "mask").data[0]];
  assert(Math.abs(drawn(frame)[3] - (alpha + (kept - alpha) * 0.5)) <= 1);
  held(frame, "mask").opacity = 0;
  assert.deepEqual(drawn(frame), Array.from(frame.source));
});

test("only the rect asked for is drawn", () => {
  const frame = noisy();
  const out = { data: new Uint8ClampedArray(7 * 5 * 4) };
  composite(frame, out, { x: 2, y: 1, w: 3, h: 2 });
  const whole = drawn(frame);
  const isInside = (i: number): boolean => { const x = i % 7, y = Math.floor(i / 7); return x >= 2 && x < 5 && y >= 1 && y < 3; };
  assert.deepEqual(Array.from(out.data), whole.map((byte, j) => (isInside(j >> 2) ? byte : 0)));
});

test("a layer shown on its own leaves out the others: pixels as they are, a mask as a tint", () => {
  const frame = noisy();
  assert.deepEqual(drawn(frame, "paint"), bytesOf(frame, "paint"));
  const tint = drawn(frame, "mask");
  assert.deepEqual(tint.filter((_, j) => j % 4 === 3), bytesOf(frame, "mask"));
  assert.equal(new Set(tint.filter((_, j) => j % 4 === 0)).size, 1);
  assert.deepEqual(drawn(frame, "gone"), drawn(frame));
});

test("a new source starts the mask again and leaves the paint", () => {
  const frame = noisy();
  const paint = bytesOf(frame, "paint");
  setSource(frame, new Uint8ClampedArray(7 * 5 * 4).fill(40), { op: "remove-background" });
  assert.deepEqual(bytesOf(frame, "mask"), Array(35).fill(40));
  assert.deepEqual(bytesOf(frame, "paint"), paint);
});

test("a frame nothing was done to has no work to send", () => {
  const frame = openedFrame(2, 1, new Uint8ClampedArray([1, 2, 3, 200, 4, 5, 6, 0]));
  frame.layers = [makeLayer(frame, "mask", "mask"), makeLayer(frame, "paint", "pixels")];
  assert.equal(workOf(frame), null);
  // The key alone is work, with no layer beside it.
  frame.sourceOp = { op: "remove-background", knobs: { tolerance: 8 } };
  assert.deepEqual(workOf(frame), { source: frame.sourceOp, layers: [] });
});

test("a tool works on the layer in hand when it is of its kind, else on the topmost that is", () => {
  const frame = openedFrame(1, 1, new Uint8ClampedArray(RED));
  frame.layers = [makeLayer(frame, "mask", "mask"), makeLayer(frame, "paint", "pixels"), makeLayer(frame, "paint-2", "pixels")];
  frame.active = "paint";
  assert.equal(layerFor(frame, "paint").id, "paint");
  assert.equal(layerFor(frame, "cut").id, "mask");
  frame.active = "mask";
  assert.equal(layerFor(frame, "paint").id, "paint-2");
  assert.deepEqual(layerFor(frame, "paints").map((layer) => layer.id), ["paint", "paint-2"]);
});
