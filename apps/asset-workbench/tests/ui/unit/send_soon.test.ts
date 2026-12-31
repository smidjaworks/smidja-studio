// A save sent a moment after the last change (lib/send_soon.ts): what goes, when, and in which
// order, on the way out too. That the layers and the prompts use it is tests/e2e/'s.

import assert from "node:assert/strict";
import { afterEach, beforeEach, test } from "node:test";
import { createSendSoon } from "../../../src/asset_workbench/ui/static/lib/send_soon.js";
import type { Send } from "../../../src/asset_workbench/ui/static/lib/send_soon.js";

const inGame = (id: string): void => { Object.defineProperty(globalThis, "location", { value: new URL(`http://127.0.0.1/games/${id}/`), configurable: true, writable: true }); };
const settled = (): Promise<void> => new Promise((done) => setImmediate(done));

// The rest after a change, ended by the test.
let rest: (() => void) | null = null;
const { setTimeout: realTimeout, clearTimeout: realClear } = globalThis;
beforeEach(() => {
  inGame("first");
  globalThis.setTimeout = ((end: () => void) => { rest = end; return 1; }) as unknown as typeof setTimeout;
  globalThis.clearTimeout = (() => { rest = null; }) as typeof clearTimeout;
});
afterEach(() => { Object.assign(globalThis, { setTimeout: realTimeout, clearTimeout: realClear }); });

// Saves by name, each on its way until the test lands it.
function server() {
  const sent: string[] = [];
  const landing: (() => void)[] = [];
  const save = (name: string): Send => ({ keepalive }) => {
    sent.push(keepalive ? `${name} outliving the page` : name);
    return new Promise<void>((done) => landing.push(done));
  };
  return { sent, save, land: () => { landing.shift()?.(); return settled(); } };
}

test("the last change goes once it has rested, and at once when flushed", async () => {
  const { sent, save, land } = server();
  const sender = createSendSoon(500);
  sender.soon(save("one"));
  sender.soon(save("two"));
  assert.deepEqual(sent, []);
  rest?.();
  await settled();
  assert.deepEqual(sent, ["two"]);
  await land();
  sender.soon(save("three"));
  let isLanded = false;
  const flushed = sender.flush().then(() => { isLanded = true; });
  await settled();
  assert.deepEqual(sent, ["two", "three"]);
  assert.equal(isLanded, false); // another game waits for this
  await land();
  await flushed;
});

test("a save waits for the one before it, and a page going away waits for none", async () => {
  const { sent, save, land } = server();
  const sender = createSendSoon(500);
  sender.soon(save("one"));
  void sender.flush();
  await settled();
  sender.soon(save("two"));
  void sender.flush();
  await settled();
  assert.deepEqual(sent, ["one"]);
  sender.leave();
  assert.deepEqual(sent, ["one", "two outliving the page"]);
  await land();
  assert.equal(sent.length, 2); // not a second time
});

test("a save that failed holds up nothing", async () => {
  const { sent, save } = server();
  const sender = createSendSoon(500);
  sender.soon(() => Promise.reject(new Error("refused")));
  void sender.flush();
  await settled();
  sender.soon(save("next"));
  void sender.flush();
  await settled();
  assert.deepEqual(sent, ["next"]);
});

test("what was changed in one game is never sent once the address names another", async () => {
  const { sent, save } = server();
  const sender = createSendSoon(500);
  sender.soon(save("first's layers"));
  inGame("second");
  sender.leave();
  await settled();
  assert.deepEqual(sent, []);
});
