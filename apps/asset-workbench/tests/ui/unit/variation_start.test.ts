// What the new-variation dialog starts on after a render that failed (stages/catalog/new_variation.tsx):
// what it was asked with. The dialog and its bar are tests/e2e/catalog/test_variation_dialogs.py's.

import assert from "node:assert/strict";
import { test } from "node:test";
import { askedAgain } from "../../../src/asset_workbench/ui/static/stages/catalog/new_variation_model.js";

test("a failed render's dialog starts on the way, the item and the words it was asked with", () => {
  assert.deepEqual(askedAgain({ instruction: "she holds it up", total: 1, start: "items", itemId: "lantern" }),
    { start: "items", itemId: "lantern", words: { itemslantern: "she holds it up" } });
  // One kept over a reload from before the way was: her picture.
  assert.deepEqual(askedAgain({ instruction: "in frost", total: 1 }), { start: "her", itemId: "", words: { her: "in frost" } });
});
