// A document and the operations that change it: the page's copy of workbench_sync's ops.py
// (docs/spec/sync.md). A document is plain fields and collections, each an ordered list of
// entities with a string `id`. The rules are the server's: operations apply in order; within a
// field the last writer wins; a `set` on an entity not there is ignored, so a removal wins over an
// edit; a `put` brings one back; a `drop` of one not there does nothing; an `order` puts the ids it
// names first and the rest after, in the order they had. Both copies answer the cases in
// libs/workbench-sync/tests/fixtures/ops.json alike (tests/e2e/core/test_board_sync.py).

export type Shape = { collections: ReadonlyArray<string> };
export type Entity = { id: string; [field: string]: unknown };
export type Doc = { [field: string]: unknown };

export type SetOp = { op: "set"; coll?: string; id?: string; fields: Record<string, unknown>; unset: string[] };
export type PutOp = { op: "put"; coll: string; id: string; entity: Entity; after?: string | null };
export type DropOp = { op: "drop"; coll: string; id: string };
export type OrderOp = { op: "order"; coll: string; ids: string[] };
export type Op = SetOp | PutOp | DropOp | OrderOp;

// Whether two JSON values are the same; the same object is answered at once, so a drawing's
// strokes kept from one version to the next cost nothing to compare.
export function same(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (typeof a !== "object" || typeof b !== "object" || a === null || b === null) return false;
  if (Array.isArray(a) !== Array.isArray(b)) return false;
  if (Array.isArray(a)) {
    const list = b as unknown[];
    return a.length === list.length && a.every((value, i) => same(value, list[i]));
  }
  const left = a as Record<string, unknown>, right = b as Record<string, unknown>;
  const keys = Object.keys(left);
  return keys.length === Object.keys(right).length && keys.every((key) => key in right && same(left[key], right[key]));
}

const rowsOf = (doc: Doc, coll: string): Entity[] => {
  const rows = doc[coll];
  return Array.isArray(rows) ? rows.filter((row): row is Entity => !!row && typeof row === "object" && typeof row.id === "string") : [];
};

// The document with each collection a fresh list (its entities shared until changed).
function opened(doc: Doc, shape: Shape): Doc {
  const out: Doc = { ...doc };
  for (const coll of shape.collections) out[coll] = rowsOf(doc, coll);
  return out;
}

// `target` with the set's fields merged in and its unset fields taken away (changed in place).
function merged<T extends Record<string, unknown>>(target: T, op: SetOp): T {
  Object.assign(target, op.fields);
  for (const key of op.unset) delete target[key];
  return target;
}

function applySet(doc: Doc, op: SetOp): boolean {
  if (op.coll == null) { merged(doc, op); return true; }
  const rows = doc[op.coll] as Entity[];
  const at = rows.findIndex((row) => row.id === op.id);
  if (at < 0) return false;
  doc[op.coll] = rows.map((row, i) => (i === at ? merged({ ...row }, op) : row));
  return true;
}

// Where an entity put after `after` goes: first for null, last when `after` is gone.
const placeAfter = (rows: Entity[], after: string | null): number => {
  if (after === null) return 0;
  const at = rows.findIndex((row) => row.id === after);
  return at < 0 ? rows.length : at + 1;
};

function applyPut(doc: Doc, op: PutOp): boolean {
  const rows = [...(doc[op.coll] as Entity[])];
  const entity = { ...op.entity, id: op.id };
  const at = rows.findIndex((row) => row.id === op.id);
  if (op.after === undefined) {
    if (at < 0) rows.push(entity); else rows[at] = entity;
  } else {
    if (at >= 0) rows.splice(at, 1);
    rows.splice(placeAfter(rows, op.after), 0, entity);
  }
  doc[op.coll] = rows;
  return true;
}

function applyDrop(doc: Doc, op: DropOp): boolean {
  doc[op.coll] = (doc[op.coll] as Entity[]).filter((row) => row.id !== op.id);
  return true;
}

function applyOrder(doc: Doc, op: OrderOp): boolean {
  const rows = doc[op.coll] as Entity[];
  const byId = new Map(rows.map((row) => [row.id, row]));
  const seen = new Set<string>();
  const named: Entity[] = [];
  for (const id of op.ids) {
    const row = byId.get(id);
    if (row && !seen.has(id)) { seen.add(id); named.push(row); }
  }
  doc[op.coll] = [...named, ...rows.filter((row) => !seen.has(row.id))];
  return true;
}

const APPLY: { [K in Op["op"]]: (doc: Doc, op: Extract<Op, { op: K }>) => boolean } = {
  set: applySet, put: applyPut, drop: applyDrop, order: applyOrder,
};

// The document with `ops` applied, and those ignored; the document given is not changed.
export function applyOps<D extends Doc>(doc: D, ops: ReadonlyArray<Op>, shape: Shape): { doc: D; ignored: Op[] } {
  const out = opened(doc, shape);
  const ignored = ops.filter((op) => !(APPLY[op.op] as (d: Doc, o: Op) => boolean)(out, op));
  return { doc: out as D, ignored };
}

// The fields of `after` that differ from `before`, and those `before` had that `after` has not.
function fieldOps(before: Record<string, unknown>, after: Record<string, unknown>, skip: ReadonlySet<string>) {
  const fields: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(after)) {
    if (!skip.has(key) && (!(key in before) || !same(before[key], value))) fields[key] = value;
  }
  const unset = Object.keys(before).filter((key) => !skip.has(key) && !(key in after));
  return { fields, unset };
}

const ID = new Set(["id"]);

function collectionOps(coll: string, before: Entity[], after: Entity[]): Op[] {
  const was = new Map(before.map((row) => [row.id, row]));
  const now = new Set(after.map((row) => row.id));
  const ops: Op[] = before.filter((row) => !now.has(row.id)).map((row) => ({ op: "drop", coll, id: row.id }));
  let previous: string | null = null;
  for (const row of after) {
    const old = was.get(row.id);
    if (!old) ops.push({ op: "put", coll, id: row.id, entity: row, after: previous });
    else if (old !== row && !same(old, row)) ops.push({ op: "set", coll, id: row.id, ...fieldOps(old, row, ID) });
    previous = row.id;
  }
  return ops;
}

// The operations that turn `before` into `after`: one per entity changed, so what two writers
// changed apart merges; an `order` when the order differs once they are applied.
export function diffOps(before: Doc, after: Doc, shape: Shape): Op[] {
  const from = opened(before, shape), to = opened(after, shape);
  const ops: Op[] = [];
  const own = fieldOps(from, to, new Set(shape.collections));
  if (Object.keys(own.fields).length || own.unset.length) ops.push({ op: "set", ...own });
  for (const coll of shape.collections) ops.push(...collectionOps(coll, from[coll] as Entity[], to[coll] as Entity[]));
  const landed = applyOps(from, ops, shape).doc;
  for (const coll of shape.collections) {
    const ids = (to[coll] as Entity[]).map((row) => row.id);
    if (!same((landed[coll] as Entity[]).map((row) => row.id), ids)) ops.push({ op: "order", coll, ids });
  }
  return ops;
}

// The ids each collection's operations name (an `order` names none).
export function touched(ops: ReadonlyArray<Op>): Map<string, Set<string>> {
  const out = new Map<string, Set<string>>();
  for (const op of ops) {
    if (op.op === "order" || op.coll == null || op.id == null) continue;
    if (!out.has(op.coll)) out.set(op.coll, new Set());
    out.get(op.coll)?.add(op.id);
  }
  return out;
}
