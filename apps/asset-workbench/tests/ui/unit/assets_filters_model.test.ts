// What the assets' filters panel ticks, read from the search's text and written back into it
// (shared/assets_filters_model.ts), and how that text is read (lib/query_text.ts).

import assert from "node:assert/strict";
import { test } from "node:test";
import { term, termsOf } from "../../../src/asset_workbench/ui/static/lib/query_text.js";
import { chosenOf, saidOf, ticked, turned, wayOf } from "../../../src/asset_workbench/ui/static/shared/assets_filters_model.js";
import { shownPick } from "../../../src/asset_workbench/ui/static/stages/assets/assets_model.js";

const same = (value: string): string => value;

test("a term is read as the server reads it: quotes, commas, a minus, and what is not finished", () => {
  const read = termsOf('fox -tag:Old,"a, b" project:"fox girl",den "red fox" say:"a \\"b\\"" "open').map(({ key, minus, values }) => [key, minus, values]);

  assert.deepEqual(read, [["", false, ["fox"]], ["tag", true, ["Old", "a, b"]], ["project", false, ["fox girl", "den"]],
    ["", false, ["red fox"]], ["say", false, ['a "b"']], ["", false, ["open"]]]);
  assert.equal(termsOf("  ").length, 0);
});

test("a value is spelled so that it is read back the same", () => {
  for (const value of ["fox", "fox girl", "a,b", 'the "red" one']) {
    assert.deepEqual(termsOf(term("tag", [value, "x"], true)), [{ raw: term("tag", [value, "x"], true), minus: true, key: "tag", value: `${value},x`, values: [value, "x"] }]);
  }
});

test("a tick joins any of the values, and taking it away leaves the others and the words", () => {
  const one = ticked("walk", "character", "sora", "any");
  const two = ticked(one, "character", "fox girl", "any");

  assert.equal(one, "walk character:sora");
  assert.equal(two, 'walk character:sora,"fox girl"');
  assert.equal(ticked(two, "character", "SORA", "any"), 'walk character:"fox girl"');
  assert.equal(ticked(one, "character", "sora", "any"), "walk");
});

test("all of them are a term each, none of them one term that takes away", () => {
  assert.equal(ticked("tag:a", "tag", "b", "all"), "tag:a tag:b");
  assert.equal(ticked("tag:a -tag:c", "tag", "b", "none"), "tag:a -tag:c,b");
  assert.equal(ticked("tag:a tag:b", "tag", "a", "all"), "tag:b");
});

test("how the ticks count is read from the text, and changing it moves them", () => {
  assert.equal(wayOf("tag:a", "tag"), null);
  assert.equal(wayOf("tag:a,b", "tag"), "any");
  assert.equal(wayOf("tag:a tag:b", "tag"), "all");
  assert.equal(wayOf("-tag:a", "tag"), "none");
  assert.equal(turned("walk tag:a,b", "tag", "any", "all"), "walk tag:a tag:b");
  assert.equal(turned("tag:a tag:b", "tag", "all", "none"), "-tag:a,b");
  assert.equal(turned("-tag:a,b tag:b", "tag", "none", "any"), "tag:b,a");
  assert.deepEqual(chosenOf("tag:a,b -tag:c", "tag", true), ["c"]);
});

test("a folded group says what is asked of it", () => {
  assert.equal(saidOf("tag:a,b -tag:c", "tag", same), "a or b, not c");
  assert.equal(saidOf("tag:a tag:b", "tag", same), "a and b");
  assert.equal(saidOf("walk", "tag", same), "");
});

test("a state typed in the search stands in the picker's stead", () => {
  assert.equal(shownPick<string>("fox", "state", "to_review"), "to_review");
  assert.equal(shownPick<string>("state:kept fox", "state", "to_review"), "kept");
  assert.equal(shownPick<string>("state:kept,dropped", "state", "to_review"), null);
});
