"use strict";

// Compose's document, edited as plain values: layers with keyed frames (see compose.py for the
// shape). Every function returns a new document and never touches the one it is given, so the
// stage can hand the old one to undo.

const SLUG = /[^a-z0-9_-]+/g;

// A layer for `set`, with an id no other layer has, riding the base's hand when it has one.
export function newLayer(set, layers, points) {
  const stem = ("l" + set.toLowerCase()).replace(SLUG, "-").slice(0, 20).replace(/^l(?=[a-z])/, "");
  const first = /^[a-z]/.test(stem) ? stem : "layer";
  let id = first;
  for (let n = 2; layers.some((layer) => layer.id === id); n++) id = `${first}-${n}`;
  return {
    id, set, to: points.includes("hand") ? "hand" : points[0] || "hand", grip: "pivot",
    mode: "fit", speed: 1, start: 0, at: 0, before: "first", after: "first",
    between: "linear", missing: "hold", order: "front", flip: false, visible: true,
    dx: 0, dy: 0, rot: 0, pin: {}, frames: {},
  };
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
