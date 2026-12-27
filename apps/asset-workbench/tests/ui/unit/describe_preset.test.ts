// Which kept question a save goes over (`savedOver`, for stages/prompts/describe_dialog.tsx), so a corrected one is
// not kept twice under one name.

import assert from "node:assert/strict";
import { test } from "node:test";
import { savedOver } from "../../../src/asset_workbench/ui/static/stages/prompts/prompts_model.js";

const MINE = { id: "q1", name: "her clothes", text: "what does she wear?", builtin: false, edited: false };

test("a question corrected under its name, or named anew, is saved over; another name with other words is a new one", () => {
  assert.equal(savedOver(MINE, "her clothes", "what does she wear, top to toe?"), "q1");
  assert.equal(savedOver(MINE, "clothes", MINE.text), "q1");
  assert.equal(savedOver(MINE, "boots", "what is on her feet?"), null);
  assert.equal(savedOver({ ...MINE, builtin: true }, "her clothes", "other"), null);
  assert.equal(savedOver(null, "her clothes", "other"), null);
});
