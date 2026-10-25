"use strict";

// The layers strip's actions as the editor runs them (the layout's arithmetic is model/layout.js):
// pick the layer the tools paint on, add, duplicate, rename, hide, fade, move, merge down, delete
// and clear one. A change to the layout is one step on its history; clearing a layer is a step on
// each frame's. Duplicating and merging change every frame's pixels, so they load the whole set.

import { fullRect, thumbOf } from "./pixels.js";
import { KINDS, layerOf } from "./model/layers.js";
import { layersNow, recordPatch } from "./model/history.js";
import {
  MAX_LAYERS, canRemove, conform, doLayout, freshId, freshName, mergeTarget, mergedData, slotOf,
} from "./model/layout.js";
import { ensureLoaded } from "./store.js";

// How long opacity moves on one layer stay one step: a slider dragged is one change.
const FADE_MERGE_MS = 1500;

export function makeLayering(env) {
  const { bump, finishOps, folder, frameCount, keepSoon, setBusy, showBanner, store } = env;
  const layout = store.layout;
  const held = () => [...store.frames.values()];

  // The layout changed: every frame held is laid out again and drawn; `changed` are the frames
  // whose pixels moved, whose work goes up again.
  function laidOut(changed = []) {
    const moved = new Set(changed);
    store.frames.forEach((f) => {
      if (!moved.has(f)) f.thumb = thumbOf(f);
    });
    finishOps(changed);
  }

  // Every frame of the set in memory, for a change that touches them all.
  async function loadAll() {
    setBusy(true);
    try {
      for (let index = 0; index < frameCount(); index++) await ensureLoaded(folder, index);
    } finally {
      setBusy(false);
    }
  }

  function choose(id) {
    if (!slotOf(layout, id) || layout.active === id) return;
    layout.active = id;
    store.frames.forEach((f) => (f.active = id));
    layout.version++;
    keepSoon();
    bump();
  }

  // Above the active layer, so what is added lands where the eye is.
  const above = () => layout.layers.findIndex((l) => l.id === layout.active) + 1;

  function full() {
    if (layout.layers.length < MAX_LAYERS) return false;
    showBanner(`a set holds ${MAX_LAYERS} layers at most`, true);
    return true;
  }

  function add(kind = "pixels") {
    if (full()) return;
    const slot = { id: freshId(layout, kind), kind, name: freshName(layout, kind), visible: true, opacity: 1 };
    doLayout(layout, store.frames, { type: "add", label: `new ${kind === "mask" ? "mask" : "layer"}`, slot, at: above(), data: null });
    choose(slot.id);
    laidOut();
  }

  async function duplicate(id) {
    const slot = slotOf(layout, id);
    if (!slot || full()) return;
    await loadAll();
    const copy = { ...slot, id: freshId(layout, slot.kind), name: `${slot.name} copy`.slice(0, 40) };
    const data = new Map();
    store.frames.forEach((f, index) => data.set(index, layerOf(f, id).data.slice()));
    const at = layout.layers.findIndex((l) => l.id === id) + 1;
    doLayout(layout, store.frames, { type: "add", label: `duplicate ${slot.name}`, slot: copy, at, data });
    choose(copy.id);
    laidOut(held());
  }

  function setProps(id, after, label) {
    const slot = slotOf(layout, id);
    if (!slot) return;
    const before = Object.fromEntries(Object.keys(after).map((k) => [k, slot[k]]));
    doLayout(layout, store.frames, { type: "props", label, id, before, after });
    laidOut();
  }

  function rename(id, name) {
    const clean = String(name || "").trim().slice(0, 40);
    const slot = slotOf(layout, id);
    if (!slot || !clean || clean === slot.name) return;
    setProps(id, { name: clean }, `rename ${slot.name}`);
  }

  function toggle(id) {
    const slot = slotOf(layout, id);
    if (slot) setProps(id, { visible: !slot.visible }, `${slot.visible ? "hide" : "show"} ${slot.name}`);
  }

  // A drag of the opacity slider is one step: moves soon after one another on the same layer
  // change the step already taken.
  function fade(id, opacity) {
    const slot = slotOf(layout, id);
    if (!slot) return;
    const last = layout.cursor === layout.ops.length ? layout.ops[layout.cursor - 1] : null;
    if (last && last.type === "props" && last.id === id && "opacity" in last.after && Date.now() - last.at < FADE_MERGE_MS) {
      last.after.opacity = opacity;
      last.at = Date.now();
      slot.opacity = opacity;
      store.frames.forEach((f) => conform(f, layout));
      layout.version++;
      laidOut();
      return;
    }
    setProps(id, { opacity }, `opacity of ${slot.name}`);
    layout.ops[layout.cursor - 1].at = Date.now();
  }

  // The layer at `from` (bottom first) moved to `to`.
  function move(from, to) {
    if (from === to || to < 0 || to >= layout.layers.length) return;
    doLayout(layout, store.frames, { type: "move", label: `move ${layout.layers[from].name}`, from, to });
    laidOut();
  }

  function remove(id) {
    const slot = slotOf(layout, id);
    if (!slot) return;
    if (!canRemove(layout, id)) {
      showBanner(`the set keeps one ${slot.kind === "mask" ? "mask" : "paint layer"} at least`, true);
      return;
    }
    const data = new Map();
    store.frames.forEach((f, index) => data.set(index, layerOf(f, id).data.slice()));
    const at = layout.layers.findIndex((l) => l.id === id);
    doLayout(layout, store.frames, { type: "remove", label: `delete ${slot.name}`, slot: { ...slot }, at, data });
    laidOut(held());
  }

  async function mergeDown(id) {
    const upper = slotOf(layout, id);
    const lower = upper && mergeTarget(layout, id);
    if (!lower) {
      showBanner("merge down takes two shown layers of one kind", true);
      return;
    }
    await loadAll();
    const data = new Map();
    store.frames.forEach((f, index) => {
      const up = layerOf(f, id);
      const low = layerOf(f, lower.id);
      data.set(index, { upper: up.data.slice(), lowerBefore: low.data.slice(), lowerAfter: mergedData(f, up, low) });
    });
    const at = layout.layers.findIndex((l) => l.id === id);
    doLayout(layout, store.frames, { type: "merge", label: `merge ${upper.name} down`, upper: { ...upper }, at, lower: lower.id, data });
    laidOut(held());
  }

  // The layer back to how it starts on `frames`, one step on each.
  function clear(id, frames) {
    const slot = slotOf(layout, id);
    if (!slot) return;
    const changed = [];
    for (const f of frames) {
      const layer = layerOf(f, id);
      if (!layer) continue;
      const before = layersNow(f, [id]);
      layer.data = KINDS[layer.kind].initial(f);
      recordPatch(f, `clear ${slot.name}`, [id], fullRect(f), before);
      changed.push(f);
    }
    finishOps(changed);
  }

  // Step the active layer down (-1) or up (+1) the list.
  function stepActive(dir) {
    const k = layout.layers.findIndex((l) => l.id === layout.active) + dir;
    if (k >= 0 && k < layout.layers.length) choose(layout.layers[k].id);
  }

  // The layers a frame has something on, read once per state of the frame and the layout.
  function painted(f) {
    const key = f.version + ":" + layout.version;
    if (!f.painted || f.painted.key !== key) {
      f.painted = { key, ids: new Set(f.layers.filter((l) => !KINDS[l.kind].isDefault(f, l)).map((l) => l.id)) };
    }
    return f.painted.ids;
  }

  // The frames held that have something on the layer, by index.
  function paintedFrames(id) {
    const out = new Set();
    store.frames.forEach((f, index) => painted(f).has(id) && out.add(index));
    return out;
  }

  return {
    choose, add, duplicate, rename, toggle, fade, move, remove, mergeDown, clear, stepActive, paintedFrames,
    paintedOn: (id) => paintedFrames(id).size,
    canRemove: (id) => canRemove(layout, id),
    canMerge: (id) => !!mergeTarget(layout, id),
  };
}
