// Play mode's rules (play.tsx runs them): which slot plays a state, what playing finds, and a plain
// platformer's physics -- gravity, a jump that reaches the height asked for, and a box as wide as
// half a character's height and as tall as `actor_h`, its feet on (x, y). The tiles marked solid and
// the solid props stop it (one-way tiles only from above); the level's floor and sides hold it.

import { clamp } from "../../lib/format.js";
import { propRect } from "./canvas_parts.js";
import type { Rect } from "./canvas_parts.js";
import { statusMeta } from "../../shared/catalog_status.js";
import { cameraMax, spawnMarker } from "./model.js";
import type { Level, Point, Slot } from "./model.js";
import { t, tn, tw, w } from "../../lib/i18n.js";

const GRAVITY = 2400; // game px / s²
const STATES = ["idle", "run", "jump", "attack"] as const;
type PlayState = (typeof STATES)[number];
type Facing = "left" | "right";
// A slot's animation name that plays a state, best first.
const NAMES: Record<PlayState, string[]> = { idle: ["idle", "stand"], run: ["run", "walk"], jump: ["jump", "fall"], attack: ["attack", "slash", "swing", "hit"] };
export const ATTACK_MS = 400;
// A state's name, as a finding says it.
const STATE_WORDS: Record<PlayState, string> = { idle: w("idle"), run: w("run"), jump: w("jump"), attack: w("attack") };

export type Body = { x: number; y: number; vx: number; vy: number; isGrounded: boolean; facing: Facing; attack: number; state: PlayState; since: number };
// What a step shows: the body, how long it has been in its state, the camera and the box.
export type PlayFrame = { x: number; y: number; facing: Facing; state: PlayState; ms: number; cameraX: number; box: Rect };
type Playing = { run: number; jump: number };
type SlotPick = { slot: Slot | null; mirrored: boolean; missing: boolean };
export type Finding = { tone: string; title: string; text: string };

// The characters (and assets) that have a slot with a sheet, by owner name.
export function playable(slots: Slot[]): Map<string, Slot[]> {
  const owners = new Map<string, Slot[]>();
  for (const slot of slots) if (slot.draw) owners.set(slot.owner, [...(owners.get(slot.owner) || []), slot]);
  return owners;
}

// The slot that plays `state` facing `facing`: one named for the state, facing that way, else
// facing right or nowhere (mirrored when facing left).
export function slotFor(slots: Slot[], state: PlayState, facing: Facing): SlotPick {
  const named = (slot: Slot): number => NAMES[state].findIndex((name) => slot.animation.toLowerCase().includes(name));
  const fits = slots.filter((slot) => slot.draw && named(slot) >= 0).sort((a, b) => named(a) - named(b));
  const own = fits.find((slot) => slot.direction === facing);
  if (own) return { slot: own, mirrored: false, missing: false };
  const other = fits.find((slot) => slot.direction === "" || slot.direction === "right") || fits[0];
  if (other) return { slot: other, mirrored: facing === "left" && other.direction !== "left", missing: false };
  if (state === "idle") return { slot: slots.find((slot) => slot.draw) || null, mirrored: facing === "left", missing: true };
  return { ...slotFor(slots, "idle", facing), missing: true };
}

// Cells a body stands on or bumps into, as "x,y".
function solidCells(level: Level): { solid: Set<string>; oneWay: Set<string> } {
  const solid = new Set<string>();
  const oneWay = new Set<string>();
  for (const layer of level.tiles || []) {
    if (layer.collision === "none") continue;
    const hard = new Set(layer.solid.map((tile) => `${tile[0]},${tile[1]}`));
    const into = layer.collision === "one_way" ? oneWay : solid;
    for (const [x, y, tx, ty] of layer.cells) if (hard.has(`${tx},${ty}`)) into.add(`${x},${y}`);
  }
  return { solid, oneWay };
}

function spawnOf(level: Level): Point {
  const marker = spawnMarker(level);
  return marker ? { x: marker.x, y: marker.y } : { x: level.tile * 2, y: level.h };
}

export function startBody(level: Level): Body {
  const start = spawnOf(level);
  return { x: start.x, y: start.y, vx: 0, vy: 0, isGrounded: false, facing: "right", attack: 0, state: "idle", since: 0 };
}

// The level as the body meets it.
type World = ReturnType<typeof worldOf>;

export function worldOf(level: Level) {
  const { solid, oneWay } = solidCells(level);
  const tile = level.tile;
  const halfW = Math.max(4, level.actor_h / 4);
  const tall = level.actor_h;
  const hits = (x: number, y: number, set: Set<string>): boolean => set.has(`${Math.floor(x / tile)},${Math.floor(y / tile)}`);
  const boxes = (level.props || []).filter((prop) => prop.solid && prop.draw).map(propRect);
  const across = (x: number, rect: Rect): boolean => x + halfW > rect.left && x - halfW < rect.left + rect.width;
  // Whether the box with feet at (x, y) overlaps a solid cell or a solid prop.
  const blocked = (x: number, y: number): boolean => {
    if (boxes.some((rect) => across(x, rect) && y > rect.top + 0.01 && y - tall < rect.top + rect.height)) return true;
    for (let cy = Math.floor((y - tall + 1) / tile); cy <= Math.floor((y - 1) / tile); cy++) {
      for (let cx = Math.floor((x - halfW) / tile); cx <= Math.floor((x + halfW - 1) / tile); cx++) if (solid.has(`${cx},${cy}`)) return true;
    }
    return false;
  };
  return { level, solid, oneWay, tile, halfW, tall, hits, boxes, across, blocked };
}

// The top of the first row between `body.y` and `ny` with a tile that holds the feet: a solid one,
// or a one-way one they were above. Every row passed is looked at, so a fast fall or a slow frame
// passes through none. Infinity when there is none.
function rowUnder(world: World, body: Body, ny: number): number {
  const { tile, halfW, solid, oneWay, hits } = world;
  const feet = [body.x - halfW + 1, body.x, body.x + halfW - 1];
  for (let row = Math.floor(body.y / tile); row <= Math.floor(ny / tile); row++) {
    const top = row * tile;
    const wasAbove = body.y <= top + 0.01;
    if (feet.some((fx) => hits(fx, top, solid) || (wasAbove && hits(fx, top, oneWay)))) return top;
  }
  return Infinity;
}

// Falling from `body.y` to `ny`: landing on the first tile or solid prop on the way; else the fall
// goes on. Answers where the feet end.
function fall(world: World, body: Body, ny: number): number {
  const { boxes, across } = world;
  const props = boxes.filter((rect) => across(body.x, rect) && body.y <= rect.top + 0.01 && ny >= rect.top).map((rect) => rect.top);
  const top = Math.min(rowUnder(world, body, ny), ...props);
  if (top === Infinity) return ny;
  body.vy = 0;
  body.isGrounded = true;
  return top;
}

// Across, then down, each stopped by what it would run into.
function moveBody(world: World, body: Body, dt: number): void {
  const { level, halfW, tall, tile, blocked } = world;
  const nx = clamp(body.x + body.vx * dt, halfW, level.w - halfW);
  if (!blocked(nx, body.y)) body.x = nx;
  let ny = body.y + body.vy * dt;
  body.isGrounded = false;
  if (body.vy > 0) ny = fall(world, body, ny);
  else if (body.vy < 0 && blocked(body.x, ny)) { ny = (Math.floor((ny - tall) / tile) + 1) * tile + tall; body.vy = 0; }
  if (ny >= level.h) { ny = level.h; body.vy = 0; body.isGrounded = true; }
  body.y = ny;
}

// One step of `dt` seconds with `held` keys down: the body moved, and what it shows.
export function stepBody(world: World, body: Body, held: Set<string>, dt: number, playing: Playing): PlayFrame {
  const dir = (held.has("runRight") ? 1 : 0) - (held.has("runLeft") ? 1 : 0);
  body.vx = dir * playing.run;
  if (dir) body.facing = dir > 0 ? "right" : "left";
  if (held.has("jump") && body.isGrounded) { body.vy = -Math.sqrt(2 * GRAVITY * playing.jump * world.tile); body.isGrounded = false; }
  body.vy += GRAVITY * dt;
  moveBody(world, body, dt);
  body.attack = Math.max(0, body.attack - dt * 1000);
  const state: PlayState = body.attack > 0 ? "attack" : !body.isGrounded ? "jump" : dir ? "run" : "idle";
  if (state !== body.state) { body.state = state; body.since = 0; }
  body.since += dt * 1000;
  const { level, halfW, tall } = world;
  const cameraX = Math.round(clamp(body.x - level.view_w / 2, 0, cameraMax(level)));
  return { x: Math.round(body.x), y: Math.round(body.y), facing: body.facing, state: body.state, ms: body.since, cameraX,
    box: { left: body.x - halfW, top: body.y - tall, width: halfW * 2, height: tall } };
}

// What each state plays, where it is missing or not approved.
function stateFindings(slots: Slot[], owner: string): Finding[] {
  const out: Finding[] = [];
  for (const state of STATES) {
    const right = slotFor(slots, state, "right");
    if (right.missing) {
      const said = tw(STATE_WORDS[state]);
      out.push({ tone: "warn", title: t("no {state}", { state: said }), text: right.slot
        ? t("{name} has no {state} slot with a sheet; idle is shown.", { name: owner, state: said })
        : t("{name} has no {state} slot with a sheet; nothing is shown.", { name: owner, state: said }) });
    } else if (right.slot && right.slot.status !== "approved") {
      out.push({ tone: "warn", title: t("{state} is {status}", { state: tw(STATE_WORDS[state]), status: statusMeta(right.slot.status).label }),
        text: t("{name} › {animation} is played here, but only approved slots go to the game.", { name: owner, animation: right.slot.animation }) });
    }
  }
  return out;
}

// What playing found about the character in this level; nothing is changed.
export function findings(level: Level, slots: Slot[], owner: string, jump: number): Finding[] {
  if (!slots.length) return [];
  const out = stateFindings(slots, owner);
  const run = slotFor(slots, "run", "left");
  if (run.slot && run.mirrored) out.push({ tone: "", title: t("walking left is mirrored"), text: t("{name} has no left-facing {animation}; left plays it flipped, as the export will.", { name: owner, animation: run.slot.animation }) });
  const standing = slots.find((slot) => slot.standing)?.standing;
  if (!standing) out.push({ tone: "", title: t("no standing height"), text: t("{name} has no standing height in catalog › characters, so the frame's height is drawn {n} px tall.", { name: owner, n: level.actor_h }) });
  out.push({ tone: "ok", title: tn(jump, "jump: {n} tile", "jump: {n} tiles"),
    text: tn(Math.floor(jump), "The jump lifts the feet {px} px; a ledge {n} tile up can be reached.", "The jump lifts the feet {px} px; a ledge {n} tiles up can be reached.", { px: jump * level.tile }) });
  return out;
}
