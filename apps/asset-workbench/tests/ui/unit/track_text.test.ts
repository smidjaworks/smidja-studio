// How a track's length and a place in it are said (lib/format.ts): in tenths while the track is under
// ten seconds, else as a clock.

import assert from "node:assert/strict";
import { test } from "node:test";
import { trackText } from "../../../src/asset_workbench/ui/static/lib/format.js";

test("a track under ten seconds says its length in tenths, a longer one as a clock", () => {
  assert.deepEqual([0.4, 2, 9.94, 10, 65].map((seconds) => trackText(seconds)), ["0.4 s", "2.0 s", "9.9 s", "0:10", "1:05"]);
});

test("one that rounds to ten seconds is ten, not nine", () => {
  assert.equal(trackText(9.97), "0:10");
});

test("a place in a track is said as its length is", () => {
  assert.equal(trackText(0.2, 0.4), "0.2 s");
  assert.equal(trackText(0, 0.4), "0.0 s");
  assert.equal(trackText(3, 65), "0:03");
});

test("a length not read yet is no length", () => {
  assert.equal(trackText(null), "–:––");
  assert.equal(trackText(0, null), "0:00");
});
