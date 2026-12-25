// What pressing render will cost, in words (stages/generate_bar.tsx costLine).

import assert from "node:assert/strict";
import { test } from "node:test";
import { costLine } from "../../../src/asset_workbench/ui/static/stages/generate_bar.js";

test("the cost reads plainly and guesses a time only from earlier images", () => {
  assert.deepEqual(costLine(8, 2, 14), { line: "8 prompts × 2 images = 16 renders", note: "about 4 min, from 14 s each so far", total: 16 });
  assert.deepEqual(costLine(1, 1, 20), { line: "1 prompt × 1 image = 1 render", note: "about 20 s, from 20 s each so far", total: 1 });
  for (const seconds of [null, undefined, 0]) assert.equal(costLine(8, 2, seconds).note, "");
  assert.equal(costLine(0, 2, 14).note, "");
});
