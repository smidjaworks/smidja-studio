// Whether a dialog's session can be kept over a reload (state/dialog_sessions.ts): what the launch
// toast asks before it adds "leave this page open until it is done".

import assert from "node:assert/strict";
import { test } from "node:test";
import { isKeepable } from "../../../src/asset_workbench/ui/static/state/dialog_sessions.js";

const withText = (text: string): boolean => isKeepable({
  id: "moves:k", kind: "moves", key: "k", slot: "k", props: {}, state: { text }, runs: {}, launched: true, told: false, dismissed: false,
});

test("a session is kept whole or in parts, and one too long for the game's preferences is not", () => {
  assert.equal(withText("x".repeat(100)), true);
  assert.equal(withText("x".repeat(30_000)), true); // in parts
  assert.equal(withText("x".repeat(60_000)), false);
});

test("a letter outside ASCII weighs what the server writes for it", () => {
  assert.equal(withText("ž".repeat(6_500)), true);
  assert.equal(withText("ž".repeat(8_000)), false);
});
