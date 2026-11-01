"use strict";

// Compose's document, edited as plain values: layers with keyed frames (see compose.py for the
// shape). Every function returns a new document and never touches the one it is given, so the
// stage can hand the old one to undo.

import { indexById } from "../../lib/collections.js";

const SLUG = /[^a-z0-9_-]+/g;

// A layer that is a drawn shadow under the base's feet, not pictures (see compose.py).
export const SHADOW = "shadow:";
export const isShadow = (layer) => layer.set === SHADOW;

// The document with composed position `position` (from 0) held for `ms` milliseconds; null lets
// it play as the base does again. Holds are compose's own: the sheet's animation keeps its timing.
export function held(doc, position, ms) {
  const { [String(position)]: _, ...holds } = doc.holds || {};
  return { ...doc, holds: ms == null ? holds : { ...holds, [String(position)]: ms } };
}

// What a layer's source is called on the page: a sheet animation as "sheet › animation" (the
// open sheet's as `sheet`'s), pictures by their name, a frame set by its own.
export function sourceLabel(set, sheet = "") {
  if (set === SHADOW) return "a shadow under the base";
  if (set.startsWith("image:")) return set.slice("image:".length);
  if (!set.startsWith("anim:")) return set;
  const rest = set.slice("anim:".length);
  const cut = rest.lastIndexOf(":");
  return cut < 0 ? `${sheet} › ${rest}` : `${rest.slice(0, cut)} › ${rest.slice(cut + 1)}`;
}

// A layer for `set`, with an id no other layer has, riding the base's hand when it has one. A
// sheet animation is named after the animation and plays at its own timing.
export function newLayer(set, layers, points, use, point) {
  const id = freeId(sourceLabel(set).split(" › ").pop(), layers);
  return {
    id, set, ...(use ? { use } : {}), to: point || (points.includes("hand") ? "hand" : points[0] || "hand"), grip: "pivot",
    mode: set.startsWith("anim:") ? "time" : "fit", speed: 1, start: 0, at: 0, before: "first", after: "first",
    between: "linear", missing: "hold", order: "front", flip: false, visible: true, lock: false,
    dx: 0, dy: 0, rot: 0, blend: "normal", opacity: 100, pin: {}, frames: {},
  };
}

// A shadow under the base: behind it, as wide as two thirds of what the base draws, a little
// soft, smaller as the feet rise.
export function newShadow(layers) {
  return {
    ...newLayer(SHADOW, layers, [], null, "pivot"), id: freeId("shadow", layers), to: "pivot",
    order: "behind", size: 66, softness: 4, shrink: true,
  };
}

// A layer's id from a name, free among the layers: "Iron Sword" -> "iron-sword", "iron-sword-2".
export function freeId(name, layers) {
  const stem = name.toLowerCase().replace(SLUG, "-").replace(/^[^a-z]+/, "").replace(/-+$/, "").slice(0, 20) || "layer";
  let id = stem;
  for (let n = 2; layers.some((layer) => layer.id === id); n++) id = `${stem}-${n}`;
  return id;
}

// The same layer again, keys and all, under a new id, right above it.
export function duplicate(layer, layers) {
  const copy = { ...layer, id: freeId(layer.id, layers), frames: { ...layer.frames }, pin: { ...layer.pin } };
  if (layer.name) copy.name = `${layer.name} copy`.slice(0, MAX_NAME);
  const at = layers.indexOf(layer) + 1;
  return { copy, layers: [...layers.slice(0, at), copy, ...layers.slice(at)] };
}

// ---- the stack (canvas 5B): one list, the base a row in it ----------------------------------

// The layers are drawn first to last, the behind ones before the base and the front ones after
// (compose.py keeps them so); the strip lists them top first with the base between. `BASE` is
// the base's row: no layer may have it as an id.
export const BASE = "@base";
export const MAX_NAME = 40;

// What the page calls a layer: its name, else its id (which stays its key).
export const nameOf = (layer) => layer.name || layer.id;

// The ids top first, the base among them.
export function stackOf(layers) {
  const side = (behind) => layers.filter((l) => (l.order === "behind") === behind).reverse().map((l) => l.id);
  return [...side(false), BASE, ...side(true)];
}

// The layers in the order `ids` (top first, the base among them) puts them: each on the side of
// the base it stands on, the list bottom first.
export function restacked(layers, ids) {
  const cut = ids.indexOf(BASE);
  const byId = indexById(layers);
  return ids
    .map((id, at) => ({ layer: byId.get(id), order: at < cut ? "front" : "behind" }))
    .filter(({ layer }) => layer)
    .map(({ layer, order }) => (layer.order === order ? layer : { ...layer, order }))
    .reverse();
}

// The row at `from` (top first, the base counted) moved to `to`.
export function moved(layers, from, to) {
  const ids = stackOf(layers);
  const [id] = ids.splice(from, 1);
  ids.splice(to, 0, id);
  return restacked(layers, ids);
}

// A layer at the top of the stack, or right under the base.
export function toFront(layers, id) {
  return restacked(layers, [id, ...stackOf(layers).filter((x) => x !== id)]);
}
export function behindBase(layers, id) {
  const ids = stackOf(layers).filter((x) => x !== id);
  ids.splice(ids.indexOf(BASE) + 1, 0, id);
  return restacked(layers, ids);
}

// How many frames a layer draws from its set: the window, or the whole set.
export const framesOf = (layer, set) => (layer.use ? layer.use[1] - layer.use[0] + 1 : set ? set.count : 0);

// The window [first, last] of a set, with what counted its frames kept inside it. [0, n-1] is the whole set.
export function windowed(layer, count, first, last) {
  const whole = first === 0 && last === count - 1;
  const size = last - first + 1;
  const pin = Object.fromEntries(Object.entries(layer.pin).filter(([, shown]) => shown === null || shown < size));
  return { use: whole ? undefined : [first, last], start: Math.min(layer.start, size - 1), pin };
}

export const mapLayer = (doc, id, change) => ({
  ...doc,
  layers: doc.layers.map((layer) => (layer.id === id ? { ...layer, ...change } : layer)),
});

// The frames a change reaches: this one, from here on, or all of them.
export function reach(scope, index, stems) {
  if (scope === "all") return stems;
  if (scope === "from") return stems.slice(index);
  return [stems[index]];
}

export function keyed(layer, stems, change) {
  const frames = { ...layer.frames };
  for (const stem of stems) frames[stem] = { ...frames[stem], ...change };
  return { ...layer, frames };
}

export function unkeyed(layer, stems) {
  const frames = { ...layer.frames };
  for (const stem of stems) delete frames[stem];
  return { ...layer, frames };
}

// Where a plan row stands against its hand: the offset and turn a key would hold to put it there.
export function offsetOf(row) {
  if (!row) return { dx: 0, dy: 0, rot: 0 };
  return {
    dx: Math.round(row.x + row.grip[0] - row.hand[0]),
    dy: Math.round(row.y + row.grip[1] - row.hand[1]),
    rot: Math.round(row.rot),
  };
}

export const label = (key) => (key ? `${key.dx >= 0 ? "+" : "−"}${Math.abs(key.dx)},${key.dy >= 0 ? "+" : "−"}${Math.abs(key.dy)}` : "");

// The scale the player draws a canvas at: whole numbers while they fit, so pixels stay square.
export function fitScale(size, width, height) {
  const fit = Math.min(width / size[0], height / size[1]);
  return fit >= 1 ? Math.min(8, Math.floor(fit)) : fit;
}
