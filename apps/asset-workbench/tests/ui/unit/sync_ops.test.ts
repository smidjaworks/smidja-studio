// The page's copy of the document rules (lib/sync/ops.ts): it answers the server's own cases, and
// what it sends turns one document into the other.

import assert from "node:assert/strict";
import { test } from "node:test";
import { applyOps, diffOps, same, touched } from "../../../src/asset_workbench/ui/static/lib/sync/ops.js";
import type { Doc, Entity, Op } from "../../../src/asset_workbench/ui/static/lib/sync/ops.js";
import fixtures from "../../../../../libs/workbench-sync/tests/fixtures/ops.json";

type Case = { name: string; before: Doc; ops: Op[]; after: Doc; ignored: number };
type Diff = { name: string; before: Doc; after: Doc };
const { collections, cases, diffs } = fixtures as unknown as { collections: string[]; cases: Case[]; diffs: Diff[] };
const shape = { collections };

for (const { name, before, ops, after, ignored } of cases) {
  test(`the server's case: ${name}`, () => {
    const given = structuredClone(before);
    const done = applyOps(before, ops, shape);
    assert.deepEqual(done.doc, after);
    assert.equal(done.ignored.length, ignored);
    assert.deepEqual(before, given, "the document given was changed");
  });
}

for (const { name, before, after } of diffs) {
  test(`the server's diff: ${name}`, () => {
    assert(same(applyOps(before, diffOps(before, after, shape), shape).doc, after));
  });
}

const items = (...rows: Entity[]): Doc => ({ items: rows, edges: [] });
const idsOf = (doc: Doc): string[] => (doc.items as Entity[]).map((row) => row.id);

test("two values are the same whatever the order of their keys, never by their looks", () => {
  assert(same({ a: 1, b: [1, { c: null }] }, { b: [1, { c: null }], a: 1 }));
  assert(!same([1, 2], [2, 1]));
  assert(!same([], {}));
  assert(!same({ a: undefined }, { b: undefined }));
  assert(!same(null, {}));
  assert(!same(1, "1"));
});

test("a change to one field sends that field alone, so another writer's stays", () => {
  const before = items({ id: "a", x: 1, y: 2, group: "g" }, { id: "b", x: 1 });
  const after = items({ id: "a", x: 5, y: 2 }, { id: "b", x: 1 });
  const ops = diffOps(before, after, shape);
  assert.deepEqual(ops, [{ op: "set", coll: "items", id: "a", fields: { x: 5 }, unset: ["group"] }]);
  const theirs = items({ id: "a", x: 1, y: 9, group: "g" });
  assert.deepEqual(applyOps(theirs, ops, shape).doc, items({ id: "a", x: 5, y: 9 }));
});

test("nothing changed sends nothing, a document with a collection missing included", () => {
  const doc = items({ id: "a", points: [1, 2] });
  assert.deepEqual(diffOps(doc, structuredClone(doc), shape), []);
  assert.deepEqual(diffOps({ items: [] }, { items: [], edges: [] }, shape), []);
});

test("an order names only what it moves; what was added meanwhile keeps its place at the end", () => {
  const [a, b, c] = ["a", "b", "c"].map((id) => ({ id }));
  const ops = diffOps(items(a, b), items(b, a), shape);
  assert.deepEqual(ops, [{ op: "order", coll: "items", ids: ["b", "a"] }]);
  assert.deepEqual(idsOf(applyOps(items(a, c, b), ops, shape).doc), ["b", "a", "c"]);
});

test("whatever two documents hold, the operations between them turn one into the other", () => {
  let last = 5;
  const below = (count: number): number => (last = (last * 16807) % 2147483647) % count;
  const some = (): Doc => {
    const ids = ["a", "b", "c", "d", "e", "f"].filter(() => below(3) > 0).sort(() => below(3) - 1);
    const rows = ids.map((id): Entity => (below(2) ? { id, x: below(3) } : { id, x: below(3), text: "t".repeat(below(3)) }));
    return below(2) ? { ...items(...rows), title: below(2) } : items(...rows);
  };
  for (let run = 0; run < 500; run++) {
    const [before, after] = [some(), some()];
    assert.deepEqual(applyOps(before, diffOps(before, after, shape), shape).doc, after);
  }
});

test("what the operations touched is said by collection, an order and the document's fields not", () => {
  const ops: Op[] = [
    { op: "set", fields: { title: "x" }, unset: [] },
    { op: "drop", coll: "items", id: "a" },
    { op: "set", coll: "items", id: "b", fields: {}, unset: [] },
    { op: "put", coll: "edges", id: "e", entity: { id: "e" } },
    { op: "order", coll: "items", ids: ["c"] },
  ];
  assert.deepEqual([...touched(ops)].map(([coll, ids]) => [coll, [...ids]]), [["items", ["a", "b"]], ["edges", ["e"]]]);
});
