// Prompts removed one after another and put back one by one (stages/prompts/rows_model.ts): each
// comes back at its own place, whatever the order, and the other rows stay as they are now.

import assert from "node:assert/strict";
import { test } from "node:test";
import { markRewriting, orderWith, placeRewrite, putBack } from "../../../src/asset_workbench/ui/static/stages/prompts/rows_model.js";
import type { BatchRow } from "../../../src/asset_workbench/ui/static/stages/prompts/prompts_model.js";

const row = (rid: string, prompt = rid): BatchRow => ({ rid, label: rid, prompt, axes: [] });
const rowsOf = (rids: string): BatchRow[] => [...rids].map((rid) => row(rid));
const said = (rows: ReadonlyArray<BatchRow>): string => rows.map((one) => one.prompt).join("");
const without = (rows: ReadonlyArray<BatchRow>, rid: string): BatchRow[] => rows.filter((one) => one.rid !== rid);

// Rows removed one after another, and the order kept beside them.
function removed(rows: BatchRow[], rids: string): { rows: BatchRow[]; order: string[] } {
  let [now, order]: [BatchRow[], string[]] = [rows, []];
  for (const rid of rids) { order = orderWith(order, now); now = without(now, rid); }
  return { rows: now, order };
}

test("neighbours removed come back in their places, undone in either order", () => {
  for (const [first, second] of ["bc", "cb"]) {
    const { rows, order } = removed(rowsOf("abcd"), "bc");
    assert.equal(said(rows), "ad");
    assert.equal(said(putBack(putBack(rows, order, row(first)), order, row(second))), "abcd");
  }
});

test("every row removed, first to last, comes back undone in any order", () => {
  for (const back of ["abc", "cba", "bca", "cab"]) {
    let { rows, order } = removed(rowsOf("abc"), "abc");
    for (const rid of back) rows = putBack(rows, order, row(rid));
    assert.equal(said(rows), "abc");
  }
});

test("only the row removed comes back: edits and rows added since stay", () => {
  const { rows, order } = removed(rowsOf("abc"), "c");
  const since = [{ ...rows[0], prompt: "A" }, rows[1], row("n")];
  assert.equal(said(putBack(since, order, row("c"))), "Abcn");
});

test("a row rewritten since is still that row, so the one beside it finds its place", () => {
  const { rows, order } = removed(rowsOf("abcd"), "c");
  const written: BatchRow = { label: "b", prompt: "x", axes: [] };
  const since = placeRewrite(markRewriting(rows, 1, "rw1"), "rw1", [written], rows[1]);
  assert.equal(since[1].rid, "b");
  assert.equal(said(putBack(since, order, row("c"))), "axcd");
});

test("a row already back is not put back twice, and one removed while edited comes back closed", () => {
  const { rows, order } = removed(rowsOf("ab"), "a");
  const editing: BatchRow = { ...row("a"), editing: true, before: { label: "a", prompt: "old" } };
  const back = putBack(rows, order, editing);
  assert.equal(said(back), "ab");
  assert.equal(back[0].editing, false);
  assert.equal(back[0].before, undefined);
  assert.equal(said(putBack(back, order, editing)), "ab");
});
