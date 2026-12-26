// The turns an import's files are sent in (stages/assets/import_model.ts): so many files to a
// request, and so many bytes, since a request is one JSON text and a browser's text has an end.

import assert from "node:assert/strict";
import { test } from "node:test";
import { turnsOf } from "../../../src/asset_workbench/ui/static/stages/assets/import_model.js";

const MB = 1024 * 1024;
const sizesOf = (...sizes: number[]) => turnsOf(sizes.map((size) => ({ size }))).map((turn) => turn.map((file) => file.size));

test("small files go twenty to a turn, in their order", () => {
  const files = Array.from({ length: 45 }, (_, at) => ({ size: 1, at }));
  const turns = turnsOf(files);
  assert.deepEqual(turns.map((turn) => turn.length), [20, 20, 5]);
  assert.deepEqual(turns.flat(), files);
  assert.deepEqual(turnsOf([]), []);
});

test("large files go fewer to a turn, and one past a turn's bytes goes alone", () => {
  assert.deepEqual(sizesOf(64 * MB, 64 * MB, 64 * MB, 1), [[64 * MB, 64 * MB], [64 * MB, 1]]);
  assert.deepEqual(sizesOf(1, 200 * MB, 1), [[1], [200 * MB], [1]]);
});
