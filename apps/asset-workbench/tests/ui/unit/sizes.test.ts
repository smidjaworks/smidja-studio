// Character heights (stages/build/sizes.ts): the page's median and drift are frame-sizer's
// (size.py median_height, survey), so a pick is flagged here as it is there.

import assert from "node:assert/strict";
import { test } from "node:test";
import { median, percent, surveyOf } from "../../../src/asset_workbench/ui/static/stages/build/sizes.js";

test("the median leaves out frames with no character", () => {
  assert.equal(median([0, 30, 10, 0, 20]), 20);
  assert.equal(median([0, 0]), 0);
  assert.equal(median([]), 0);
});

test("a median between two heights is the whole number the server says", () => {
  // Python rounds a half to the even number.
  assert.deepEqual([median([20, 21]), median([21, 22]), median([10, 20])], [20, 22, 15]);
});

test("a frame is off past the flag, not at it, and one with no character never is", () => {
  const survey = surveyOf([100, 110, 111, 89, 90, 0], 10, 100);
  assert.deepEqual(survey.off, [2, 3]);
  assert.deepEqual([survey.target, survey.min, survey.max], [100, 89, 111]);
  assert.deepEqual(survey.frames[5], { height: 0, drift: 0, off: false });
});

test("the flag holds exactly where a division would round past it", () => {
  // 0.07 * 100 is 7.000000000000001.
  assert.deepEqual(surveyOf([107], 7, 100).off, []);
});

test("with no target given the heights are held against their own median", () => {
  const survey = surveyOf([50, 100, 100]);
  assert.deepEqual([survey.target, survey.off, survey.frames[0].drift], [100, [0], -0.5]);
  assert.deepEqual(surveyOf([]), { target: 0, frames: [], min: 0, max: 0, off: [] });
});

test("a drift is said as a signed whole percent", () => {
  assert.deepEqual([0.16, -0.31, 0, 0.004, -0.004].map(percent), ["+16%", "−31%", "0%", "0%", "0%"]);
});
