// A drawing's strokes (panels/board/ink_model.ts): thinned, put into a drawing, rubbed out.

import assert from "node:assert/strict";
import { test } from "node:test";
import { erase, putStroke, thin } from "../../../src/asset_workbench/ui/static/panels/board/ink_model.js";
import type { BoardItem, InkItem, NoteItem, Stroke } from "../../../src/asset_workbench/ui/static/panels/board/model.js";

const strokeOf = (points: number[], more: Partial<Stroke> = {}): Stroke => ({ pen: "pen", colour: "#ffffff", size: 2, points, ...more });
const drawing = (strokes: Stroke[], more: Partial<InkItem> = {}): InkItem =>
  ({ id: "i", kind: "ink", x: 0, y: 0, w: 200, h: 100, vw: 200, vh: 100, strokes, ...more });
const NOTE: NoteItem = { id: "n", kind: "note", x: 0, y: 0, w: 200, h: 100, text: "" };
const inkIn = (items: BoardItem[]): InkItem[] => items.filter((item): item is InkItem => item.kind === "ink");
const linesIn = (items: BoardItem[]): number[][] => inkIn(items).flatMap((item) => item.strokes.map((stroke) => stroke.points));

// The points of a drawing's strokes where they lie on the board.
const onBoard = ({ x, y, w, h, vw, vh, strokes }: InkItem): number[][] =>
  strokes.map(({ points }) => points.map((value, i) => (i % 2 ? y + (value * h) / vh : x + (value * w) / vw)));

test("a straight line is thinned to its ends and a corner is kept", () => {
  const straight = Array.from({ length: 50 }, (_, i) => [i * 2, i]).flat();
  assert.deepEqual(thin(straight, 0.5), [0, 0, 98, 49]);
  assert.deepEqual(thin([0, 0, 5, 0.1, 10, 0, 10, 5, 10, 10], 0.5), [0, 0, 10, 0, 10, 10]);
  assert.deepEqual(thin([0, 0, 5, 3, 10, 0], 3), [0, 0, 10, 0]);
});

test("a dot stays a dot", () => {
  assert.deepEqual(thin([1.04, 2.06], 0.5), [1, 2.1]);
});

test("a loop closed on its first point and a line drawn back over itself keep their far side", () => {
  assert.deepEqual(thin([0, 0, 10, 0, 10, 10, 0, 10, 0, 0], 0.5), [0, 0, 10, 0, 10, 10, 0, 10, 0, 0]);
  assert.deepEqual(thin([0, 0, 50, 0, 100, 0, 50, 0], 0.5), [0, 0, 100, 0, 50, 0]);
});

test("a stroke makes a drawing whose box holds it, and lies where it was drawn", () => {
  const put = putStroke([NOTE], strokeOf([100, 50, 160, 90]), null, false);
  assert(put);
  const [made] = inkIn(put.items);
  assert.deepEqual([put.items.length, put.into], [2, made.id]);
  assert.deepEqual([made.x, made.y, made.w, made.h], [97, 47, 66, 46]);
  assert.deepEqual(onBoard(made), [[100, 50, 160, 90]]);
});

test("a stroke near the drawing being made joins it and one far off starts another, unless told to join", () => {
  const items: BoardItem[] = [drawing([strokeOf([10, 10, 20, 20])])];
  const near = putStroke(items, strokeOf([300, 50, 320, 60]), "i", false);
  assert(near);
  assert.deepEqual([near.into, inkIn(near.items).map((ink) => ink.strokes.length)], ["i", [2]]);
  const far = putStroke(items, strokeOf([900, 50, 920, 60]), "i", false);
  assert(far);
  assert.notEqual(far.into, "i");
  assert.deepEqual(inkIn(far.items).map((ink) => ink.strokes.length), [1, 1]);
  const forced = putStroke(items, strokeOf([900, 50, 920, 60]), "i", true);
  assert.equal(forced?.into, "i");
  assert.deepEqual(linesIn(items), [[10, 10, 20, 20]]); // the items given are as they were
});

test("a stroke past a drawing's left and top moves its box and leaves its other strokes in place", () => {
  // Drawn at half its own size.
  const small = drawing([strokeOf([20, 20, 40, 40])], { x: 100, y: 100, w: 100, h: 50 });
  const before = onBoard(small)[0];
  const put = putStroke([small], strokeOf([80, 90, 120, 110]), "i", true);
  assert(put);
  const [grown] = inkIn(put.items);
  assert(grown.x < 80 && grown.y < 90);
  const [old, added] = onBoard(grown);
  const isNear = (points: number[], wanted: number[]): boolean => points.every((value, i) => Math.abs(value - wanted[i]) <= 1);
  assert(isNear(old, before), `${old} is not ${before}`);
  assert(isNear(added, [80, 90, 120, 110]), `${added}`);
});

test("a stroke too long for one goes in pieces that meet, its pressure cut alike", () => {
  const count = 4500;
  const points = Array.from({ length: count }, (_, i) => [i / 10, 0]).flat();
  const pressure = Array.from({ length: count }, (_, i) => i / count);
  const put = putStroke([], strokeOf(points, { pressure }), null, false);
  assert(put);
  const [made] = inkIn(put.items);
  assert.equal(inkIn(put.items).length, 1);
  assert(made.strokes.length > 1);
  for (const stroke of made.strokes) {
    assert(stroke.points.length <= 4000);
    assert.equal(stroke.pressure?.length, stroke.points.length / 2);
  }
  made.strokes.slice(1).forEach((stroke, at) => assert.deepEqual(stroke.points.slice(0, 2), made.strokes[at].points.slice(-2)));
  assert.equal(made.strokes.at(-1)?.pressure?.at(-1), pressure.at(-1));
});

test("a board full of ink takes no more", () => {
  const full = drawing([strokeOf(Array(400_000 - 4).fill(1))]);
  assert(putStroke([full], strokeOf([0, 0, 1, 1]), "i", true));
  assert.equal(putStroke([full], strokeOf([0, 0, 1, 1, 2, 2]), "i", true), null);
});

test("alt erases only what is in reach of a straight line", () => {
  const items: BoardItem[] = [drawing([strokeOf([0, 50, 200, 50], { pressure: [0, 1] })])];
  const at = (x: number, y: number): BoardItem[] => erase(items, { x, y }, 8, true);
  // The eraser's 8 and half the stroke's 2 reach 9 to each side.
  assert.deepEqual(linesIn(at(100, 50)), [[0, 50, 91, 50], [109, 50, 200, 50]]);
  assert.deepEqual(inkIn(at(100, 50))[0].strokes.map((stroke) => stroke.pressure), [[0, 0.46], [0.55, 1]]);
  assert.deepEqual(linesIn(at(198, 50)), [[0, 50, 189, 50]]);
  // Nothing in reach is no change, so no step to undo.
  assert.equal(at(100, 80), items);
});

test("the eraser takes a stroke whole where it passes between two points", () => {
  const items: BoardItem[] = [NOTE, drawing([strokeOf([0, 50, 200, 50]), strokeOf([0, 90, 200, 90])])];
  assert.deepEqual(linesIn(erase(items, { x: 100, y: 52 }, 8, false)), [[0, 90, 200, 90]]);
  assert.equal(erase(items, { x: 100, y: 70 }, 8, false), items);
});

test("a drawing left with no strokes goes, and a dot is erased whole either way", () => {
  const items: BoardItem[] = [NOTE, drawing([strokeOf([50, 50])])];
  for (const cut of [true, false]) assert.deepEqual(erase(items, { x: 52, y: 50 }, 8, cut), [NOTE]);
});

test("the eraser's reach is the board's, whatever size the drawing is shown at", () => {
  // Shown at half its size: 8 on the board is 16 in the drawing's own units.
  const items: BoardItem[] = [drawing([strokeOf([0, 50, 200, 50])], { w: 100, h: 50 })];
  assert.deepEqual(linesIn(erase(items, { x: 50, y: 25 }, 8, true)), [[0, 50, 83, 50], [117, 50, 200, 50]]);
});
