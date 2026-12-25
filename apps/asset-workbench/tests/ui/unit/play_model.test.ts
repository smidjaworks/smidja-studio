// Play mode's rules (panels/level/play_model.ts): the fall, the jump, what stops the body, which
// slot plays a state and what playing finds.

import assert from "node:assert/strict";
import { test } from "node:test";
import { findings, playable, slotFor, startBody, stepBody, worldOf } from "../../../src/asset_workbench/ui/static/panels/level/play_model.js";
import type { Body, PlayFrame } from "../../../src/asset_workbench/ui/static/panels/level/play_model.js";
import type { Level, Prop, Slot, TileLayer } from "../../../src/asset_workbench/ui/static/panels/level/model.js";

const TILE = 16;
const PLAYING = { run: 140, jump: 3 };

function levelOf(more: Partial<Level> = {}): Level {
  return {
    id: "l", area_id: "a", w: 320, h: 900, view_w: 160, view_h: 90, tile: TILE, actor_h: 32, sprites: [], props: [],
    markers: [{ name: "spawn", x: 160, y: 640 }], tiles: [], export: { folder: "", engine: "godot", live: false },
    budget_mb: 32, created: "", updated: "", ...more,
  };
}

// The cells of a block, all of them the one solid tile.
function block(left: number, top: number, wide: number, tall: number, collision: TileLayer["collision"] = "solid"): TileLayer {
  const cells = Array.from({ length: wide * tall }, (_, i) => [left + (i % wide), top + Math.floor(i / wide), 0, 0]);
  return { name: "ground", tileset_id: null, src: 16, collision, solid: [[0, 0]], cells };
}

const crate = (more: Partial<Prop> = {}): Prop =>
  ({ picture: "p", name: "crate", x: 200, y: 640, scale: 1, flip: false, front: false, solid: true, draw: { image: "", w: 32, h: 32 }, ...more });

// The body `seconds` on with `keys` held, and the last step's frame.
function played(level: Level, keys: string[], seconds: number, dt = 1 / 60, body: Body = startBody(level)): { body: Body; frame: PlayFrame; top: number } {
  const world = worldOf(level);
  const held = new Set(keys);
  let frame = stepBody(world, body, held, dt, PLAYING);
  let top = body.y;
  for (let at = dt; at < seconds; at += dt) { frame = stepBody(world, body, held, dt, PLAYING); top = Math.min(top, body.y); }
  return { body, frame, top };
}

test("a fall lands on the first floor however fast", () => {
  const floor = 640;
  for (const collision of ["solid", "one_way"] as const) for (const thick of [1, 4]) for (const dt of [1 / 60, 1 / 30, 0.05]) {
    for (let drop = 16; drop <= 600; drop += 1) {
      const level = levelOf({ markers: [{ name: "spawn", x: 160, y: floor - drop }], tiles: [block(0, 40, 20, thick, collision)] });
      const world = worldOf(level);
      const body = startBody(level);
      for (let step = 0; step < 150; step += 1) stepBody(world, body, new Set(), dt, PLAYING);
      assert(body.y === floor && body.isGrounded, `${collision}, ${thick} thick, ${dt} s a step, from ${drop} up: at ${body.y}`);
    }
  }
});

test("with no tile under it the body stands on the level's floor and stays inside its sides", () => {
  const level = levelOf({ h: 700 });
  const { body, frame } = played(level, ["runRight"], 4);
  assert.deepEqual([body.y, body.isGrounded, body.x], [700, true, 320 - 8]);
  assert.equal(frame.cameraX, 160);
  assert.equal(played(level, ["runLeft"], 4).frame.cameraX, 0);
});

test("a jump reaches the height asked for, within a step's fall", () => {
  const level = levelOf({ tiles: [block(0, 40, 20, 1)] });
  const { body } = played(level, [], 0.1);
  const { top } = played(level, ["jump"], 0.4, 1 / 240, body);
  const risen = 640 - top;
  assert(risen <= 3 * TILE && risen > 3 * TILE - 3, `the jump rose ${risen}`);
});

test("a wall stops the run and a one-way platform does not", () => {
  const ground = block(0, 40, 20, 1);
  const walled = played(levelOf({ tiles: [ground, block(14, 36, 1, 4)] }), ["runRight"], 2);
  assert(walled.body.x + 8 < 14 * TILE + 1 && walled.body.x + 8 > 14 * TILE - 4, `stopped at ${walled.body.x}`);
  const passed = played(levelOf({ tiles: [ground, block(14, 38, 1, 1, "one_way")] }), ["runRight"], 2);
  assert.equal(passed.body.x, 312);
});

test("a jump passes a one-way platform from below and lands on it; a solid one stops the head", () => {
  const ground = block(0, 40, 20, 1);
  const { body: standing } = played(levelOf({ tiles: [ground] }), [], 0.1);
  const through = levelOf({ tiles: [ground, block(0, 38, 20, 1, "one_way")] });
  const { body } = played(through, ["jump"], 0.2, 1 / 60, { ...standing });
  assert.equal(played(through, [], 1, 1 / 60, body).body.y, 38 * TILE);
  const { top } = played(levelOf({ tiles: [ground, block(0, 36, 20, 1)] }), ["jump"], 0.4, 1 / 60, { ...standing });
  assert.equal(top - 32, 37 * TILE);
});

test("a solid prop holds the feet and one that is not solid does not", () => {
  const level = (solid: boolean) => levelOf({ h: 640, markers: [{ name: "spawn", x: 200, y: 500 }], props: [crate({ solid })] });
  assert.equal(played(level(true), [], 1).body.y, 608);
  assert.equal(played(level(false), [], 1).body.y, 640);
});

test("play starts at the spawn marker, else at the first, else in the level's corner", () => {
  const markers = [{ name: "door", x: 1, y: 2 }, { name: "Spawn", x: 3, y: 4 }];
  const starts = [markers, markers.slice(0, 1), []].map((some) => startBody(levelOf({ markers: some })));
  assert.deepEqual(starts.map(({ x, y }) => [x, y]), [[3, 4], [1, 2], [32, 900]]);
});

test("the state shown is the attack, then the air, then the run, and its time starts over", () => {
  const level = levelOf({ tiles: [block(0, 40, 20, 1)] });
  const { body, frame } = played(level, ["runLeft"], 0.5);
  assert.deepEqual([frame.state, frame.facing], ["run", "left"]);
  body.attack = 100;
  const world = worldOf(level);
  const struck = stepBody(world, body, new Set(["runLeft", "jump"]), 0.05, PLAYING);
  assert.deepEqual([struck.state, struck.ms], ["attack", 50]);
  assert.equal(stepBody(world, body, new Set(), 0.05, PLAYING).state, "jump");
});

const SHEET = { image: "", sheet_w: 1, sheet_h: 1, frames: [], durations: [], loop: true };
const slotOf = (animation: string, direction: string, more: Partial<Slot> = {}): Slot =>
  ({ id: `${animation}-${direction}`, owner_kind: "character", owner: "Fox", animation, direction, status: "approved", standing: 60, draw: SHEET, ...more });

test("a state plays its own slot, the best name first, turned round when only the other side is drawn", () => {
  const slots = [slotOf("walk", "right"), slotOf("run cycle", "right"), slotOf("idle", ""), slotOf("walk", "left")];
  const picked = (...asked: Parameters<typeof slotFor>) => { const { slot, mirrored, missing } = slotFor(...asked); return [slot?.id, mirrored, missing]; };
  assert.deepEqual(picked(slots, "run", "right"), ["run cycle-right", false, false]);
  assert.deepEqual(picked(slots, "run", "left"), ["walk-left", false, false]);
  assert.deepEqual(picked(slots, "idle", "left"), ["idle-", true, false]);
  assert.deepEqual(picked(slots, "attack", "right"), ["idle-", false, true]);
  assert.deepEqual(picked([slotOf("idle", "", { draw: null })], "idle", "right"), [undefined, false, true]);
});

test("only an owner with a sheet can be played", () => {
  const slots = [slotOf("idle", ""), slotOf("run", ""), slotOf("idle", "", { owner: "Imp", draw: null })];
  assert.deepEqual([...playable(slots)].map(([owner, some]) => [owner, some.length]), [["Fox", 2]]);
});

test("playing says what is missing, not approved, mirrored or not measured", () => {
  const slots = [slotOf("idle", "", { standing: null }), slotOf("run", "right", { status: "needs_review", standing: null })];
  assert.deepEqual(findings(levelOf(), slots, "Fox", 1).map(({ title }) => title),
    ["run is to review", "no jump", "no attack", "walking left is mirrored", "no standing height", "jump: 1 tile"]);
  const whole = ["idle", "run", "jump", "attack"].flatMap((name) => [slotOf(name, "left"), slotOf(name, "right")]);
  assert.deepEqual(findings(levelOf(), whole, "Fox", 2.5).map(({ title, text }) => [title, text]),
    [["jump: 2.5 tiles", "The jump lifts the feet 40 px; a ledge 2 tiles up can be reached."]]);
  assert.deepEqual(findings(levelOf(), [], "Fox", 3), []);
});
