// Recolour's arithmetic (shared/colour_math.ts) says what sprite-packer's recolour.py writes: the
// colours wanted here are that module's own answers (`assign`, `moved_colours`) for the same table.

import assert from "node:assert/strict";
import { test } from "node:test";
import { hexOf, hexToRgb, isStill, lchOf, movedColour, packed, recolourerOf, sorterOf } from "../../../src/asset_workbench/ui/static/shared/colour_math.js";
import type { Group, Move, Table } from "../../../src/asset_workbench/ui/static/shared/colour_math.js";

type Rgb = [number, number, number];
const groupOf = (id: string, tone: Group["tone"], colour: string, shades: string[]): Group =>
  ({ id, tone, colour, count: shades.length, shades: shades.map((shade) => ({ colour: shade, count: 1 })) });
const RED = groupOf("g1", "red", "#c83c28", ["#5a1410", "#c83c28", "#f08c6e"]);
const BLUE = groupOf("g2", "blue", "#1e2850", ["#1e2850", "#4664b4"]);
const GREY = groupOf("g3", "black", "#202224", ["#202224", "#9a9c9e"]);
const tableOf = (...groups: Group[]): Table =>
  ({ version: 1, groups, frames: 1, pixels: 7, colours: 7, considered: 7, reduced: false, merged: 0 });
const TABLE = tableOf(RED, BLUE, GREY);

test("a colour is in the group of the shade nearest to it", () => {
  const sorter = sorterOf(TABLE);
  const colours: Rgb[] = [[200, 60, 40], [90, 20, 16], [130, 40, 30], [70, 100, 180], [33, 34, 36], [250, 250, 250], [0, 0, 0], [128, 64, 128]];
  assert.deepEqual(colours.map((colour) => sorter(...colour)), [0, 0, 0, 1, 2, 0, 2, 1]);
  assert.equal(sorterOf(tableOf())(1, 2, 3), -1);
  // As near to two: the first in the table's order.
  assert.equal(sorterOf(tableOf(BLUE, { ...BLUE, id: "again" }))(30, 40, 80), 0);
});

const TO_BLUE = { target: "#2850c8" };
const MIXED = { target: "#30a050", hue: -30, saturation: 0.5, lightness: 5 };
const MOVED: [Group, Rgb, Move, Rgb][] = [
  [RED, [200, 60, 40], { hue: 120 }, [0, 144, 54]],
  [RED, [200, 60, 40], { saturation: 0 }, [116, 116, 116]],
  [RED, [200, 60, 40], { saturation: 2.5 }, [255, 0, 0]],
  [RED, [200, 60, 40], { lightness: -20 }, [130, 0, 0]],
  [RED, [200, 60, 40], { lightness: 100 }, [255, 206, 178]],
  [RED, [200, 60, 40], TO_BLUE, [40, 80, 200]],
  [RED, [200, 60, 40], MIXED, [145, 158, 103]],
  [RED, [90, 20, 16], TO_BLUE, [5, 21, 80]],
  [RED, [90, 20, 16], { ...TO_BLUE, flat: true }, [40, 80, 200]],
  [RED, [90, 20, 16], { ...TO_BLUE, flat: true, lightness: 10 }, [66, 112, 234]],
  [BLUE, [70, 100, 180], { hue: 120 }, [167, 69, 63]],
  [BLUE, [70, 100, 180], TO_BLUE, [57, 125, 255]],
  [BLUE, [70, 100, 180], MIXED, [214, 236, 128]],
  // A grey group takes the target's chroma as it is.
  [GREY, [154, 156, 158], { hue: 120 }, [158, 155, 155]],
  [GREY, [154, 156, 158], TO_BLUE, [167, 224, 255]],
  [GREY, [154, 156, 158], MIXED, [249, 255, 205]],
];

test("a moved colour is the byte the server writes", () => {
  for (const [group, from, move, wanted] of MOVED) {
    assert.deepEqual(movedColour(...from, group, move), wanted, `${group.id} ${from} by ${JSON.stringify(move)}`);
  }
});

test("a move of nothing is still, and gives the colour back to the byte", () => {
  for (const move of [undefined, {}, { hue: 0, saturation: 1, lightness: 0 }]) assert(isStill(move));
  for (const move of [{ hue: 1 }, { saturation: 0 }, { lightness: -1 }, TO_BLUE]) assert(!isStill(move));
  assert.deepEqual(movedColour(1, 2, 3, RED, { hue: 0 }), [1, 2, 3]);
});

test("a look moves its groups alone, and a locked one stays", () => {
  const sorter = sorterOf(TABLE);
  const look = recolourerOf(TABLE, { g1: TO_BLUE }, sorter);
  assert(look);
  // Asked twice: the second answer is a kept one.
  for (let time = 0; time < 2; time++) {
    assert.equal(look(200, 60, 40), packed(40, 80, 200));
    assert.equal(look(70, 100, 180), -1);
  }
  assert.equal(recolourerOf(TABLE, {}, sorter), null);
  assert.equal(recolourerOf(TABLE, { g1: { hue: 0 }, gone: TO_BLUE }, sorter), null);
  assert.equal(recolourerOf(tableOf({ ...RED, locked: true }, BLUE), { g1: TO_BLUE }, sorter), null);
});

test("a colour reads from its hex and back", () => {
  for (const hex of ["#000000", "#0a0b0c", "#ffffff", "#c83c28"]) assert.equal(hexOf(...hexToRgb(hex)), hex);
  const [lightness, chroma] = lchOf("#ffffff");
  assert(Math.abs(lightness - 1) < 1e-6 && chroma < 1e-6);
});
