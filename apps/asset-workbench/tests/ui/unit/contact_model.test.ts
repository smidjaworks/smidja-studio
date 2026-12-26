// A line-up's figures: what is typed over what was found, why it cannot stand so, and what the
// sheet is asked for (shared/contact_model.ts).

import assert from "node:assert/strict";
import { test } from "node:test";
import { askedOf, figureOf, whyNot } from "../../../src/asset_workbench/ui/static/shared/contact_model.js";
import type { Found, LineUp, Told } from "../../../src/asset_workbench/ui/static/shared/contact_model.js";

const PICTURES = [{ id: "sora", name: "Sora" }, { id: "emperor", name: "the emperor" }];
const foundAt = (id: string, head: number, soles: number, why: Found["why"] = null): Found => ({ id, head, soles, rows: 400, why });
const lineUp = (told: Record<string, Told> = {}, emperor: Found = foundAt("emperor", 100, 300)): LineUp =>
  ({ against: "sora", told, found: new Map([["sora", foundAt("sora", 150, 310)], ["emperor", emperor]]) });

test("a figure reads as it was found, as tall beside the first as it was drawn", () => {
  const { head, soles, tall } = figureOf("emperor", lineUp());
  assert.deepEqual([head.value, soles.value, tall.value], ["100", "300", "125"]);
  assert.equal(figureOf("emperor", lineUp({ emperor: { head: "140" } })).tall.value, "100");
  assert.equal(figureOf("sora", lineUp({ sora: { tall: "80" } })).tall.value, "100"); // the first is the measure
});

test("a field emptied stays empty with what was found behind it, and counts as found", () => {
  const emptied = lineUp({ emperor: { head: "", tall: " " } });
  assert.deepEqual(figureOf("emperor", emptied).head, { value: "", found: "100" });
  assert.equal(whyNot(PICTURES, emptied), null);
  assert.deepEqual(askedOf({ columns: "4", tile: "256", caption: "prompt" }, "one-scale", PICTURES, emptied).figures!.emperor,
    { name: "the emperor", head: null, soles: null, tall: null });
});

test("a number may have a comma, and only what was typed is asked", () => {
  const typed = lineUp({ sora: { tall: "80" }, emperor: { soles: "290", tall: "112,5" } });
  assert.deepEqual(askedOf({ columns: 3, tile: "128", caption: "seed" }, "one-scale", PICTURES, typed), {
    layout: "one-scale", columns: 3, tile: 128, caption: "seed", against: "sora",
    figures: { sora: { name: "Sora", head: null, soles: null, tall: null }, emperor: { name: "the emperor", head: null, soles: 290, tall: 112.5 } },
  });
  assert.deepEqual(askedOf({ columns: 3, tile: 128, caption: "seed" }, "grid", PICTURES, typed), { layout: "grid", columns: 3, tile: 128, caption: "seed" });
});

test("what cannot stand so is named, whatever stands in its field", () => {
  for (const told of [{ head: "x" }, { head: "300" }, { soles: "401" }, { head: "1.5" }, { head: "-1" }]) {
    assert(/^the emperor: the top of the head goes above the soles/.test(whyNot(PICTURES, lineUp({ emperor: told }))!));
  }
  for (const tall of ["", "5", "2000", "112,5"]) assert.equal(whyNot(PICTURES, lineUp({ emperor: { tall } })), null);
  for (const tall of ["0", "4", "2001", "tall"]) assert(/^the emperor: how tall goes/.test(whyNot(PICTURES, lineUp({ emperor: { tall } }))!));
});

test("a picture with its background, an empty one and one gone are named", () => {
  const why = (reason: Found["why"]) => whyNot(PICTURES, lineUp({}, foundAt("emperor", 0, 0, reason)));
  assert(/^the emperor has its background still/.test(why("uncut")!));
  assert.equal(why("empty"), "nothing shows in the emperor");
  assert(/^the emperor is gone from disk/.test(why("gone")!));
});
