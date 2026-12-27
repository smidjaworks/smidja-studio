// What is typed into a form and not saved (lib/unsaved.ts): only what differs from the thing as saved
// is held, by the game and the thing, and a reload is asked about while some of it is worth asking.

import assert from "node:assert/strict";
import { test } from "node:test";
import { createDrafts, holdsUnsaved } from "../../../src/asset_workbench/ui/static/lib/unsaved.js";

type Form = { name: string; tags: string[] };
const SAVED: Form = { name: "Moss Imp", tags: ["swamp"] };

const inGame = (id: string): void => { Object.defineProperty(globalThis, "location", { value: new URL(`http://127.0.0.1/games/${id}/`), configurable: true, writable: true }); };

test("only what differs from the thing as saved is held, and nothing when nothing does", () => {
  const drafts = createDrafts<Form>();
  drafts.keep("a", { name: "Imp", tags: ["swamp"] }, SAVED);
  assert.deepEqual(drafts.of("a", SAVED), { name: "Imp" });
  assert.deepEqual(drafts.of("b", SAVED), {});
  // Saved by another way meanwhile with the same words: nothing is unsaved.
  assert.deepEqual(drafts.of("a", { ...SAVED, name: "Imp" }), {});
  drafts.keep("a", { name: "Moss Imp" }, SAVED);
  assert.equal(drafts.has("a"), false);
});

test("a reload is asked about while something is held, and not once it is forgotten", () => {
  const drafts = createDrafts<Form>();
  assert.equal(holdsUnsaved(), false);
  drafts.keep("a", { name: "Imp" }, SAVED);
  assert.equal(holdsUnsaved(), true);
  drafts.forget("a");
  assert.equal(holdsUnsaved(), false);
});

test("a store says what is worth asking about", () => {
  const drafts = createDrafts<Form>({ asks: (kept) => !!kept.name });
  drafts.keep("a", { tags: [] }, SAVED);
  assert.equal(holdsUnsaved(), false);
  assert.deepEqual(drafts.of("a", SAVED), { tags: [] });
  drafts.keep("a", { name: "Imp", tags: [] }, SAVED);
  assert.equal(holdsUnsaved(), true);
  drafts.forget("a");
});

test("another game's form of the same name holds nothing of this one's", () => {
  const drafts = createDrafts<Form>();
  inGame("first");
  drafts.keep("new", { name: "Imp" }, SAVED);
  inGame("second");
  assert.equal(drafts.has("new"), false);
  inGame("first");
  assert.deepEqual(drafts.of("new", SAVED), { name: "Imp" });
  drafts.forget("new");
});

test("a list changed here keeps what another place saved into it since, and does not bring back what it took out", () => {
  const drafts = createDrafts<Form>();
  const start = { ...SAVED, tags: ["swamp", "small", "old"] };
  drafts.keep("a", { tags: ["swamp", "small", "mine"] }, start); // "old" taken out, "mine" put in
  assert.deepEqual(drafts.of("a", { ...start, tags: ["swamp", "old", "theirs"] }).tags, ["swamp", "mine", "theirs"]);
  // The very same change saved elsewhere: nothing is unsaved.
  assert.deepEqual(drafts.of("a", { ...start, tags: ["swamp", "small", "mine"] }), {});
  drafts.forget("a");
});

test("a list may hold two of the same, and one of them taken out takes one", () => {
  const drafts = createDrafts<Form>();
  drafts.keep("a", { tags: ["step"] }, { ...SAVED, tags: ["step", "step"] });
  assert.deepEqual(drafts.of("a", { ...SAVED, tags: ["step", "step", "growl"] }).tags, ["step", "growl"]);
  drafts.forget("a");
});

test("an answer that comes once another game is shown is kept in the game it was asked in", () => {
  const drafts = createDrafts<Form>();
  inGame("second");
  drafts.keep("new", { name: "Imp" }, SAVED, "first");
  assert.deepEqual(drafts.of("new", SAVED), {});
  assert.deepEqual(drafts.of("new", SAVED, "first"), { name: "Imp" });
  drafts.forget("new", "first");
  assert.equal(holdsUnsaved(), false);
});

test("what was typed for things that went with another is forgotten, and a renamed one keeps it", () => {
  const drafts = createDrafts<Form>();
  drafts.keep("swamp:new:", { name: "Reeds" }, SAVED);
  drafts.keep("cave:new:", { name: "Moss" }, SAVED);
  drafts.forgetWhere((key) => key.startsWith("swamp:"));
  assert.equal(drafts.has("swamp:new:"), false);
  drafts.move("cave:new:", "hall:new:");
  assert.equal(drafts.has("cave:new:"), false);
  assert.deepEqual(drafts.of("hall:new:", SAVED), { name: "Moss" });
  drafts.forget("hall:new:");
  assert.equal(holdsUnsaved(), false);
});
