// The undo history a place keeps of its state (lib/history.ts).

import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { createHistory } from "../../../src/asset_workbench/ui/static/lib/history.js";

const { now } = Date;
afterEach(() => { Date.now = now; });

test("no more states are kept than the limit, the oldest dropped first", () => {
  const history = createHistory<number>({ limit: 3 });
  for (let state = 0; state < 6; state++) history.record(state);
  assert.deepEqual(history.size, { past: 3, future: 0 });
  assert.deepEqual([6, 5, 4, 3].map((state) => history.undo(state)), [5, 4, 3, undefined]);
  assert.deepEqual(history.size, { past: 0, future: 3 });
  assert.deepEqual([3, 4, 5, 6].map((state) => history.redo(state)), [4, 5, 6, undefined]);
});

test("a limit under one still keeps the last step", () => {
  const history = createHistory<string>({ limit: 0 });
  history.record("a");
  history.record("b");
  assert.deepEqual([history.undo("c"), history.canUndo], ["b", false]);
});

test("a change after an undo drops what could be redone", () => {
  const history = createHistory<string>({ limit: 10 });
  history.record("a");
  history.record("b");
  history.undo("c");
  assert.equal(history.canRedo, true);
  history.record("b2");
  assert.equal(history.canRedo, false);
  assert.deepEqual(history.size, { past: 2, future: 0 });
});

test("changes in one group close together are one step, and an undo ends the group", () => {
  const history = createHistory<string | number>({ limit: 10, mergeMs: 60000 });
  for (const state of [1, 12, 120]) history.record(state, "fps");
  assert.equal(history.size.past, 1);
  history.record("x", "loop");
  assert.equal(history.size.past, 2);
  assert.equal(history.undo("y"), "x");
  history.record("y", "loop");
  assert.equal(history.size.past, 2);
});

test("a group is a step of its own again after a pause, each change starting the wait anew", () => {
  const history = createHistory<number>({ mergeMs: 500 });
  const recordAt = (at: number): number => { Date.now = () => at; history.record(at, "fps"); return history.size.past; };
  assert.deepEqual([1000, 1499, 1998, 2498].map(recordAt), [1, 1, 1, 2]);
  assert.equal(history.peek(), 2498);
});

test("changes in no group never merge", () => {
  const history = createHistory<number>({ mergeMs: 60000 });
  history.record(1);
  history.record(2);
  assert.equal(history.size.past, 2);
});

test("peek leaves the step where it is, and a cleared history has none", () => {
  const history = createHistory<string>();
  assert.equal(history.peek(), undefined);
  history.record("a", "typing");
  assert.deepEqual([history.peek(), history.canUndo], ["a", true]);
  history.clear();
  assert.deepEqual([history.canUndo, history.canRedo, history.undo("b")], [false, false, undefined]);
  // The group went with it: the next change is not merged into nothing.
  history.record("c", "typing");
  assert.equal(history.undo("d"), "c");
});
