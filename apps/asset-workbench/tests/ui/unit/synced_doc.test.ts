// A document the server alone writes, as the page holds it (lib/sync/synced_doc.ts), against a
// server of the test's own: what is sent and when, a change made elsewhere, a send that fails. That
// the page's real storage, events and requests carry it is tests/e2e/core/test_board_sync.py's.

import assert from "node:assert/strict";
import { afterEach, beforeEach, test } from "node:test";
import { ServerError } from "../../../src/asset_workbench/ui/static/lib/api.js";
import { CLIENT } from "../../../src/asset_workbench/ui/static/lib/sync/stream.js";
import { SyncedDoc } from "../../../src/asset_workbench/ui/static/lib/sync/synced_doc.js";
import type { Batch, Kept, Outside, SyncStatus } from "../../../src/asset_workbench/ui/static/lib/sync/synced_doc.js";

type Row = { id: string; text?: string };
type Board = { items: Row[] };

// The stream of what changed on the server, told by the test.
class FakeStream extends EventTarget {
  static last: FakeStream | null = null;
  constructor() { super(); FakeStream.last = this; }
  close(): void { FakeStream.last = null; }
}
const say = (kind: string, data: object = {}): void => {
  FakeStream.last?.dispatchEvent(new MessageEvent(kind, { data: JSON.stringify(data) }));
};
const sayChanged = (rev: number, client = "someone"): void => say("doc", { doc: "board/1", rev, client, batch: 1 });

// A pause asked for, let go by the test.
type Pause = { ms: number; end: () => void };
let pauses: Pause[] = [];
const { setTimeout: realTimeout } = globalThis;

beforeEach(() => {
  localStorage.clear();
  Object.assign(globalThis, { EventSource: FakeStream });
  pauses = [];
  globalThis.setTimeout = ((end: () => void, ms: number) => pauses.push({ ms, end })) as unknown as typeof setTimeout;
});
afterEach(() => { globalThis.setTimeout = realTimeout; });

// Every answer already given is heard.
const settled = (): Promise<void> => new Promise((done) => setImmediate(done));

// A send as it reached the server, answered by the test.
type Sent = { batch: Batch; land: (kept: Partial<Kept<Board>>) => Promise<void>; fail: (error: unknown) => Promise<void> };

function opened(first: Board = { items: [] }) {
  const page = {
    local: null as Board | null, sent: [] as Sent[], statuses: [] as SyncStatus[], errors: [] as unknown[],
    outside: [] as (Outside<Board> | null)[], kept: { doc: first, rev: 1, scope: "game" } as Kept<Board>,
  };
  const doc = new SyncedDoc<Board>({
    key: "board/1", shape: { collections: ["items"] }, local: () => page.local,
    wire: {
      read: () => Promise.resolve(page.kept),
      send: (batch) => new Promise((resolve, reject) => page.sent.push({
        batch,
        land: (kept) => { page.kept = { ...page.kept, ...kept }; resolve(page.kept); return settled(); },
        fail: (error) => { reject(error); return settled(); },
      })),
    },
    onLocal: (next, outside) => { page.local = next; page.outside.push(outside); },
    onStatus: (status) => page.statuses.push(status), onError: (error) => page.errors.push(error),
  });
  return { doc, page, start: async () => { page.local = await doc.start(); } };
}

const rows = (...ids: string[]): Board => ({ items: ids.map((id) => ({ id })) });
const idsOf = (board: Board | null): string[] => (board?.items ?? []).map((row) => row.id);
const namedIn = (batch: Batch): unknown[] => batch.ops.map((op) => ("id" in op ? op.id : op.op));
const refusal = () => new ServerError(400, { code: "board.limit_reached", message: "no", params: { max: 8 } });

test("one batch is out at a time, and what changed meanwhile goes in the next", async () => {
  const { doc, page, start } = opened();
  await start();
  page.local = rows("a");
  doc.push();
  page.local = rows("a", "b");
  doc.push();
  assert.equal(page.sent.length, 1);
  await page.sent[0].land({ doc: rows("a"), rev: 2 });
  assert.deepEqual(page.sent.map(({ batch }) => namedIn(batch)), [["a"], ["b"]]);
  assert(page.sent[1].batch.seq > page.sent[0].batch.seq);
  assert.equal(page.statuses.at(-1), "saving");
  await page.sent[1].land({ doc: rows("a", "b"), rev: 3 });
  assert.equal(page.statuses.at(-1), "saved");
  assert.deepEqual(page.outside, []); // the page already looked so
  doc.close();
});

test("a change made elsewhere while a batch is out lands with the page's own put back on it", async () => {
  const { doc, page, start } = opened({ items: [{ id: "a", text: "fox" }] });
  await start();
  page.local = { items: [{ id: "a", text: "vixen" }] };
  doc.push();
  page.local = { items: [{ id: "a", text: "vixen" }, { id: "mine" }] };
  // Two revs on: the batch and someone else's put.
  await page.sent[0].land({ doc: { items: [{ id: "a", text: "vixen" }, { id: "theirs" }] }, rev: 3 });
  assert.deepEqual(idsOf(page.local).sort(), ["a", "mine", "theirs"]);
  assert.deepEqual([...page.outside[0]?.changed.get("items") ?? []], ["theirs"]);
  assert.deepEqual(namedIn(page.sent[1].batch), ["mine"]);
  doc.close();
});

test("the stream's news of another writer is read and laid under the page's changes; its own is not", async () => {
  const { doc, page, start } = opened(rows("a"));
  await start();
  page.kept = { doc: rows("a", "theirs"), rev: 2, scope: "game" };
  sayChanged(2, CLIENT);
  say("doc", { doc: "board/2", rev: 9, client: "someone", batch: 1 });
  await settled();
  assert.deepEqual(idsOf(page.local), ["a"]);

  page.local = rows("a", "mine");
  sayChanged(2);
  await settled();
  assert.deepEqual(idsOf(page.local).sort(), ["a", "mine", "theirs"]);
  assert.deepEqual(namedIn(page.sent[0].batch), ["mine"]);
  doc.close();
});

test("news that comes while a batch is out is read once the batch has landed", async () => {
  const { doc, page, start } = opened();
  await start();
  page.local = rows("a");
  doc.push();
  sayChanged(3);
  await settled();
  assert.deepEqual(page.outside, []);
  // The answer was made before the other change: rev 2, with the news of rev 3 already in.
  const landing = page.sent[0].land({ doc: rows("a"), rev: 2 });
  page.kept = { doc: rows("a", "theirs"), rev: 3, scope: "game" };
  await landing;
  assert.deepEqual(idsOf(page.local), ["a", "theirs"]);
  doc.close();
});

test("a send with no answer is sent again as it was, after longer and longer pauses", async () => {
  const { doc, page, start } = opened();
  await start();
  page.local = rows("a");
  doc.push();
  await page.sent[0].fail(new TypeError("Failed to fetch"));
  assert.equal(page.statuses.at(-1), "offline");
  pauses[0].end();
  await page.sent[1].fail(new ServerError(503, {}));
  pauses[1].end();
  assert.deepEqual(pauses.map(({ ms }) => ms), [500, 1000]);
  // The same batch, so the server knows it when the first try did reach it.
  assert.deepEqual(page.sent.map(({ batch }) => batch.seq), Array(3).fill(page.sent[0].batch.seq));
  await page.sent[2].land({ doc: rows("a"), rev: 2 });
  assert.equal(page.statuses.at(-1), "saved");
  assert.deepEqual(page.errors, []);

  // The next trouble starts from the shortest pause again.
  page.local = rows("a", "b");
  doc.push();
  await page.sent[3].fail(new TypeError("Failed to fetch"));
  assert.equal(pauses[2].ms, 500);
  doc.close();
});

test("a refused change stops the sending until the document is read again", async () => {
  const { doc, page, start } = opened(rows("kept"));
  await start();
  page.local = rows("kept", "a");
  const waiting = doc.flush();
  const no = refusal();
  await Promise.all([assert.rejects(waiting, no), page.sent[0].fail(no)]);
  assert.deepEqual([page.statuses.at(-1), page.errors, pauses], ["failed", [no], []]);
  await assert.rejects(doc.flush(), no);
  assert.equal(page.sent.length, 1);

  await doc.reload();
  assert.deepEqual(idsOf(page.local), ["kept"]);
  page.local = rows("kept", "b");
  const again = doc.flush();
  await page.sent[1].land({ doc: rows("kept", "b"), rev: 2 });
  await again;
  doc.close();
});

test("a flush with nothing to send is done at once", async () => {
  const { doc, page, start } = opened(rows("a"));
  await start();
  await doc.flush();
  assert.deepEqual(page.sent, []);
  doc.close();
});

test("what was not sent is put back on after a reload, in its own game only", async () => {
  const before = opened();
  await before.start();
  before.page.local = rows("a");
  before.doc.push();
  before.page.local = rows("a", "b");
  before.doc.close();

  const elsewhere = opened();
  elsewhere.page.kept.scope = "another game";
  await elsewhere.start();
  assert.deepEqual(idsOf(elsewhere.page.local), []);
  elsewhere.doc.close();

  const after = opened(rows("theirs"));
  await after.start();
  assert.deepEqual(idsOf(after.page.local).sort(), ["a", "b", "theirs"]);
  after.doc.push();
  await after.page.sent[0].land({ doc: rows("a", "b", "theirs"), rev: 2 });
  after.doc.close();

  const last = opened(rows("a", "b", "theirs"));
  await last.start();
  assert.equal(last.page.local, last.page.kept.doc); // nothing was left to put back
  last.doc.close();
});
