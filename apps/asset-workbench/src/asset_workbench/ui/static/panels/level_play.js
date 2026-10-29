"use strict";

// Play mode: a character run through the level in the page. It starts on the spawn marker, runs
// (arrows or A / D), jumps (space, up or W) and attacks (X); the tiles marked solid and the solid props
// stop it (one-way tiles only from above), the level's floor and sides hold it, and the camera follows, so the parallax
// moves as it will in the game. Each state plays the character's slot for it -- idle, run (or walk),
// jump, attack -- and a missing one falls back to idle, which the findings say. Nothing is saved.
//
// The physics is a plain platformer's: gravity, a jump that reaches the height asked for, and a box
// as wide as half a character's height and as tall as `actor_h`, its feet on (x, y).

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { propRect } from "./level_canvas.js";
import { html } from "../lib/html.js";
import { EmptyState, GoTo } from "../ui/empty.js";
import { clamp, plural } from "../lib/format.js";
import { defineKeys, useKeymap } from "../lib/keymap.js";

// Play mode's keys (lib/keymap.js), held while the game runs.
defineKeys("level.play", {
  runLeft: { keys: ["arrowleft", "a"], label: "run left" },
  runRight: { keys: ["arrowright", "d"], label: "run right" },
  jump: { keys: ["arrowup", "w", "space"], label: "jump" },
  attack: { keys: ["x"], label: "attack" },
  exit: { keys: ["escape"], label: "back to edit", fixed: true },
});
import { Switch } from "../ui/toggles.js";
import { SelectBox } from "../ui/select.js";
import { NumberField } from "../ui/fields.js";

const GRAVITY = 2400; // game px / s²
const STATES = ["idle", "run", "jump", "attack"];
// A slot's animation name that plays a state, best first.
const NAMES = { idle: ["idle", "stand"], run: ["run", "walk"], jump: ["jump", "fall"], attack: ["attack", "slash", "swing", "hit"] };
const ATTACK_MS = 400;
// A key in a field that takes text is the field's; a switch or a button just clicked keeps the game's keys.
const inText = (event) => {
  const el = event.target;
  return !!el && (el.tagName === "TEXTAREA" || el.tagName === "SELECT" || el.isContentEditable ||
    (el.tagName === "INPUT" && !["checkbox", "radio", "button"].includes(el.type)));
};
const STATUS_WORDS = { approved: "approved", needs_review: "in review", in_progress: "in progress", planned: "planned", missing: "missing" };

// The characters (and assets) that have a slot with a sheet, by owner name.
export function playable(slots) {
  const owners = new Map();
  for (const s of slots) if (s.draw) owners.set(s.owner, [...(owners.get(s.owner) || []), s]);
  return owners;
}

// The slot that plays `state` facing `facing`: one named for the state, facing that way, else
// facing right or nowhere (mirrored when facing left). {slot, mirrored, missing}.
export function slotFor(slots, state, facing) {
  const named = (s) => NAMES[state].findIndex((n) => s.animation.toLowerCase().includes(n));
  const fits = slots.filter((s) => s.draw && named(s) >= 0).sort((a, b) => named(a) - named(b));
  const own = fits.find((s) => s.direction === facing);
  if (own) return { slot: own, mirrored: false, missing: false };
  const other = fits.find((s) => s.direction === "" || s.direction === "right") || fits[0];
  if (other) return { slot: other, mirrored: facing === "left" && other.direction !== "left", missing: false };
  if (state === "idle") return { slot: slots.find((s) => s.draw) || null, mirrored: facing === "left", missing: true };
  return { ...slotFor(slots, "idle", facing), missing: true };
}

// Cells a body stands on or bumps into: {solid: Set("x,y"), oneWay: Set}.
function solidCells(level) {
  const solid = new Set();
  const oneWay = new Set();
  for (const layer of level.tiles || []) {
    if (layer.collision === "none") continue;
    const hard = new Set(layer.solid.map((t) => `${t[0]},${t[1]}`));
    const into = layer.collision === "one_way" ? oneWay : solid;
    for (const [x, y, tx, ty] of layer.cells) if (hard.has(`${tx},${ty}`)) into.add(`${x},${y}`);
  }
  return { solid, oneWay };
}

function spawnOf(level) {
  const marker = level.markers.find((m) => m.name.toLowerCase() === "spawn") || level.markers[0];
  return marker ? { x: marker.x, y: marker.y } : { x: level.tile * 2, y: level.h };
}

// The game: runs while `on`, answers the body ({x, y, facing, state, ms}) and the camera. Esc calls `onExit`.
export function usePlay({ on, level, run, jump, slow, onExit }) {
  const [frame, setFrame] = useState(null);
  const held = useRef(new Set());
  const body = useRef(null);

  // The keys held (the level.play scope of lib/keymap.js), by action, until let go.
  const press = (id) => (event) => {
    if (inText(event)) return false;
    event.preventDefault();
    if (id === "attack" && body.current && !held.current.has("attack")) body.current.attack = ATTACK_MS;
    held.current.add(id);
    return true;
  };
  useKeymap("level.play", {
    runLeft: press("runLeft"),
    runRight: press("runRight"),
    jump: press("jump"),
    attack: press("attack"),
    exit: (event) => (inText(event) ? false : onExit()),
  }, {
    active: on,
    typing: true,
    onUp: (event, key, id) => { if (id) held.current.delete(id); },
  });

  useEffect(() => {
    if (!on) { setFrame(null); return undefined; }
    const start = spawnOf(level);
    body.current = { x: start.x, y: start.y, vx: 0, vy: 0, ground: false, facing: "right", attack: 0, state: "idle", since: 0, ms: 0 };
    const { solid, oneWay } = solidCells(level);
    const t = level.tile;
    const halfW = Math.max(4, level.actor_h / 4);
    const tall = level.actor_h;
    const hits = (x, y, set) => set.has(`${Math.floor(x / t)},${Math.floor(y / t)}`);
    const boxes = (level.props || []).filter((p) => p.solid && p.draw).map(propRect);
    const across = (x, r) => x + halfW > r.left && x - halfW < r.left + r.width;
    // Whether the box with feet at (x, y) overlaps a solid cell or a solid prop.
    const blocked = (x, y) => {
      if (boxes.some((r) => across(x, r) && y > r.top + 0.01 && y - tall < r.top + r.height)) return true;
      for (let cy = Math.floor((y - tall + 1) / t); cy <= Math.floor((y - 1) / t); cy++) {
        for (let cx = Math.floor((x - halfW) / t); cx <= Math.floor((x + halfW - 1) / t); cx++) if (solid.has(`${cx},${cy}`)) return true;
      }
      return false;
    };
    let last = performance.now();
    let raf = 0;
    const step = (now) => {
      const dt = Math.min(0.05, (now - last) / 1000) * (slow ? 0.25 : 1);
      last = now;
      const b = body.current;
      const keys = held.current;
      const dir = (keys.has("runRight") ? 1 : 0) - (keys.has("runLeft") ? 1 : 0);
      b.vx = dir * run;
      if (dir) b.facing = dir > 0 ? "right" : "left";
      if (keys.has("jump") && b.ground) { b.vy = -Math.sqrt(2 * GRAVITY * jump * t); b.ground = false; }
      b.vy += GRAVITY * dt;
      // Across, then down, each stopped by what it would run into.
      let nx = clamp(b.x + b.vx * dt, halfW, level.w - halfW);
      if (blocked(nx, b.y)) nx = b.x;
      b.x = nx;
      let ny = b.y + b.vy * dt;
      b.ground = false;
      if (b.vy > 0) {
        // Landing: on a solid cell, on a one-way one the feet were above, or on the level's floor.
        const row = Math.floor(ny / t);
        const wasAbove = b.y <= row * t + 0.01;
        const under = [b.x - halfW + 1, b.x, b.x + halfW - 1].some((fx) => hits(fx, ny, solid) || (wasAbove && hits(fx, ny, oneWay)));
        const prop = boxes.find((r) => across(b.x, r) && b.y <= r.top + 0.01 && ny >= r.top);
        if (prop && (!under || prop.top < row * t)) { ny = prop.top; b.vy = 0; b.ground = true; }
        else if (under) { ny = row * t; b.vy = 0; b.ground = true; }
      } else if (b.vy < 0 && blocked(b.x, ny)) {
        ny = (Math.floor((ny - tall) / t) + 1) * t + tall;
        b.vy = 0;
      }
      if (ny >= level.h) { ny = level.h; b.vy = 0; b.ground = true; }
      b.y = ny;
      b.attack = Math.max(0, b.attack - dt * 1000);
      const state = b.attack > 0 ? "attack" : !b.ground ? "jump" : dir ? "run" : "idle";
      if (state !== b.state) { b.state = state; b.since = 0; }
      b.since += dt * 1000;
      const cameraX = Math.round(clamp(b.x - level.view_w / 2, 0, level.w - level.view_w));
      setFrame({ x: Math.round(b.x), y: Math.round(b.y), facing: b.facing, state: b.state, ms: b.since, cameraX,
        box: { left: b.x - halfW, top: b.y - tall, width: halfW * 2, height: tall } });
      raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => { cancelAnimationFrame(raf); held.current.clear(); };
  }, [on, level, run, jump, slow]);
  return frame;
}

// What playing found about the character in this level; nothing is changed.
export function findings(level, slots, owner, jump) {
  const out = [];
  if (!slots.length) return out;
  for (const state of STATES) {
    const right = slotFor(slots, state, "right");
    if (right.missing) {
      out.push({ tone: "warn", title: `No ${state}`, text: `${owner} has no ${state} slot with a sheet; ${right.slot ? "idle" : "nothing"} is shown.` });
    } else if (right.slot.status !== "approved") {
      out.push({ tone: "warn", title: `${state[0].toUpperCase()}${state.slice(1)} is ${STATUS_WORDS[right.slot.status] || right.slot.status}`,
        text: `${owner} › ${right.slot.animation} is played here, but only approved slots go to the game.` });
    }
  }
  const run = slotFor(slots, "run", "left");
  if (run.slot && run.mirrored) out.push({ tone: "", title: "Walking left is mirrored", text: `${owner} has no left-facing ${run.slot.animation}; left plays it flipped, as the export will.` });
  const standing = slots.find((s) => s.standing)?.standing;
  if (!standing) out.push({ tone: "", title: "No standing height", text: `${owner} has no standing height in catalog › characters, so the frame's height is drawn ${level.actor_h} px tall.` });
  out.push({ tone: "ok", title: `Jump: ${plural(jump, "tile")}`, text: `The jump lifts the feet ${jump * level.tile} px; a ledge ${plural(Math.floor(jump), "tile")} up can be reached.` });
  return out;
}

// The right column in play mode: who plays, how fast, and what playing found.
export function PlayPanel({ owners, owner, onOwner, settings, onSettings, found, frame }) {
  const num = (key, min, max) => (e) => { const n = Number(e.currentTarget.value); if (e.currentTarget.value !== "" && n >= min && n <= max) onSettings({ [key]: n }); };
  return html`<div class="lv-inspect">
    <div class="lv-inspect-head"><b>play</b><span class="hint">a try in the page; nothing is saved</span></div>
    <div class="knob"><span class="knob-label">as</span>
      <${SelectBox} label="play as" value=${owner || ""} placeholder="choose who plays…"
        options=${[...owners.keys()].map((name) => ({ value: name, label: name, detail: plural(owners.get(name).length, "slot") }))}
        onChange=${(e) => onOwner(e.currentTarget.value)} /></div>
    ${owners.size === 0 && html`<${EmptyState} inline needs title="needs a character with a sheet"
      action=${html`<${GoTo} href="#/catalog">catalog<//>`}>A pack or animate save of a slot's frame set gives it one.<//>`}
    <${NumberField} label="run" unit="px/s" min=${10} max=${2000} step=${10} value=${String(settings.run)} onInput=${num("run", 10, 2000)} />
    <${NumberField} label="jump" unit="tiles" min=${0.5} max=${20} step=${0.5} value=${String(settings.jump)} onInput=${num("jump", 0.5, 20)} />
    <${Switch} label="boxes" checked=${settings.boxes} onChange=${(e) => onSettings({ boxes: e.currentTarget.checked })} />
    <${Switch} label="slow ×0.25" checked=${settings.slow} onChange=${(e) => onSettings({ slow: e.currentTarget.checked })} />
    ${frame && html`<p class="hint mono" role="status">${frame.state} · ${frame.x}, ${frame.y}</p>`}
    <span class="cap">what playing found</span>
    ${found.length === 0
      ? html`<p class="hint">Choose who plays.</p>`
      : found.map((f, i) => html`<div key=${i} class=${"lv-finding " + f.tone}><b>${f.title}</b><span class="hint">${f.text}</span></div>`)}
  </div>`;
}
