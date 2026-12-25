// How a table is sorted by its headings (lib/table_sort.ts).

import assert from "node:assert/strict";
import { test } from "node:test";
import { ariaSortOf, nextSort, sortedRows } from "../../../src/asset_workbench/ui/static/lib/table_sort.js";
import type { SortValue } from "../../../src/asset_workbench/ui/static/lib/table_sort.js";

type Row = { n: SortValue; isSecond?: boolean };
const ROWS: Row[] = [{ n: 10 }, { n: null }, { n: 2 }, { n: "" }, { n: 2, isSecond: true }, { n: 33 }];

test("numbers sort as numbers, none last whichever way, equal values in the order they had", () => {
  const [up, down] = (["ascending", "descending"] as const).map((direction) => sortedRows(ROWS, (row) => row.n, direction));
  assert.deepEqual(up.map((row) => row.n), [2, 2, 10, 33, null, ""]);
  assert.deepEqual(down.map((row) => row.n), [33, 10, 2, 2, null, ""]);
  assert.deepEqual([up, down].map((rows) => rows.findIndex((row) => row.isSecond)), [1, 3]);
  assert.equal(ROWS[0].n, 10); // a copy: the rows given are as they were
});

test("words sort case aside, the numbers in them as numbers", () => {
  assert.deepEqual(sortedRows(["b10", "B2", "a"], (word) => word, "ascending"), ["a", "B2", "b10"]);
});

test("a heading sorts by its column and turns around when pressed again", () => {
  assert.deepEqual(nextSort(null, "seed"), { column: "seed", direction: "ascending" });
  assert.deepEqual(nextSort({ column: "seed", direction: "ascending" }, "seed"), { column: "seed", direction: "descending" });
  assert.deepEqual(nextSort({ column: "seed", direction: "descending" }, "size", "descending"), { column: "size", direction: "descending" });
});

test("only the heading sorted by says so", () => {
  const sort = { column: "seed", direction: "descending" } as const;
  assert.deepEqual([ariaSortOf(sort, "seed"), ariaSortOf(sort, "size"), ariaSortOf(null, "seed")], ["descending", "none", "none"]);
});
