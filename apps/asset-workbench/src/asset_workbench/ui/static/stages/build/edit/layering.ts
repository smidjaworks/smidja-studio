// The layers strip's actions as the editor runs them (the layout's arithmetic is model/layout.ts):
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
import type { EditStore } from "./store.js";
import type { Toaster } from "../../../ui/banner.js";
import type { Frame, Layer, LayerKindName, MergedData, Pixels, Slot, SlotProps } from "./model/types.js";
import { t } from "../../../lib/i18n.js";

// How long opacity moves on one layer stay one step: a slider dragged is one change.
const FADE_MERGE_MS = 1500;

export type LayeringEnv = {
  bump: () => void;
  finishOps: (frames: Frame[]) => void;
  folder: string;
  frameCount: () => number;
  keepSoon: () => void;
  setBusy: StateSetter<boolean>;
  showBanner: Toaster;
  store: EditStore;
};

export type Layering = {
  choose: (id: string) => void;
  add: (kind?: LayerKindName) => void;
  duplicate: (id: string) => Promise<void>;
  rename: (id: string, name: string) => void;
  toggle: (id: string) => void;
  fade: (id: string, opacity: number) => void;
  move: (from: number, to: number) => void;
  remove: (id: string) => void;
  mergeDown: (id: string) => Promise<void>;
  clear: (id: string, frames: Frame[]) => void;
  stepActive: (dir: number) => void;
  paintedFrames: (id: string) => Set<number>;
  paintedOn: (id: string) => number;
  canRemove: (id: string) => boolean;
  canMerge: (id: string) => boolean;
};

// Every frame held is laid out by the layout, so each has a layer for every slot.
const layerIn = (f: Frame, id: string): Layer => layerOf(f, id)!; // conform gave every frame each slot's layer

const held = (env: LayeringEnv): Frame[] => [...env.store.frames.values()];

// The layout changed: every frame held is laid out again and drawn; `changed` are the frames
// whose pixels moved, whose work goes up again.
function laidOut(env: LayeringEnv, changed: Frame[] = []): void {
  const moved = new Set(changed);
  env.store.frames.forEach((f) => {
    if (!moved.has(f)) f.thumb = thumbOf(f);
  });
  env.finishOps(changed);
}

// Every frame of the set in memory, for a change that touches them all.
async function loadAll(env: LayeringEnv): Promise<void> {
  env.setBusy(true);
  try {
    for (let index = 0; index < env.frameCount(); index++) await ensureLoaded(env.folder, index);
  } finally {
    env.setBusy(false);
  }
}

function choose(env: LayeringEnv, id: string): void {
  const { layout } = env.store;
  if (!slotOf(layout, id) || layout.active === id) return;
  layout.active = id;
  env.store.frames.forEach((f) => (f.active = id));
  layout.version++;
  env.keepSoon();
  env.bump();
}

const indexOf = (env: LayeringEnv, id: string | null): number => env.store.layout.layers.findIndex((l) => l.id === id);

function isFull(env: LayeringEnv): boolean {
  if (env.store.layout.layers.length < MAX_LAYERS) return false;
  env.showBanner.error(t("a set holds {n} layers at most", { n: MAX_LAYERS }));
  return true;
}

function add(env: LayeringEnv, kind: LayerKindName = "pixels"): void {
  const { layout } = env.store;
  if (isFull(env)) return;
  const slot: Slot = { id: freshId(layout, kind), kind, name: freshName(layout, kind), visible: true, opacity: 1 };
  // Above the active layer, so what is added lands where the eye is.
  doLayout(layout, env.store.frames, { type: "add", label: `new ${kind === "mask" ? "mask" : "layer"}`, slot, at: indexOf(env, layout.active) + 1, data: null });
  choose(env, slot.id);
  laidOut(env);
}

// Each frame's pixels on layer `id`, by index, copied.
function copiesOf(env: LayeringEnv, id: string): Map<number, Pixels> {
  const data = new Map<number, Pixels>();
  env.store.frames.forEach((f, index) => data.set(index, layerIn(f, id).data.slice()));
  return data;
}

async function duplicate(env: LayeringEnv, id: string): Promise<void> {
  const { layout } = env.store;
  const slot = slotOf(layout, id);
  if (!slot || isFull(env)) return;
  await loadAll(env);
  const copy = { ...slot, id: freshId(layout, slot.kind), name: `${slot.name} copy`.slice(0, 40) };
  doLayout(layout, env.store.frames, { type: "add", label: `duplicate ${slot.name}`, slot: copy, at: indexOf(env, id) + 1, data: copiesOf(env, id) });
  choose(env, copy.id);
  laidOut(env, held(env));
}

function setProps(env: LayeringEnv, id: string, after: SlotProps, label: string): void {
  const slot = slotOf(env.store.layout, id);
  if (!slot) return;
  const keys = Object.keys(after) as (keyof SlotProps)[]; // `after` holds slot props only
  const before = Object.fromEntries(keys.map((key) => [key, slot[key]])) as SlotProps; // the same keys, read off the slot
  doLayout(env.store.layout, env.store.frames, { type: "props", label, id, before, after });
  laidOut(env);
}

function rename(env: LayeringEnv, id: string, name: string): void {
  const clean = String(name || "").trim().slice(0, 40);
  const slot = slotOf(env.store.layout, id);
  if (!slot || !clean || clean === slot.name) return;
  setProps(env, id, { name: clean }, `rename ${slot.name}`);
}

// A drag of the opacity slider is one step: moves soon after one another on the same layer
// change the step already taken.
function fade(env: LayeringEnv, id: string, opacity: number): void {
  const { layout } = env.store;
  const slot = slotOf(layout, id);
  if (!slot) return;
  const last = layout.cursor === layout.ops.length ? layout.ops[layout.cursor - 1] : null;
  if (last && last.type === "props" && last.id === id && "opacity" in last.after && Date.now() - last.time < FADE_MERGE_MS) {
    last.after.opacity = opacity;
    last.time = Date.now();
    slot.opacity = opacity;
    env.store.frames.forEach((f) => conform(f, layout));
    layout.version++;
    laidOut(env);
    return;
  }
  setProps(env, id, { opacity }, t("opacity of {name}", { name: slot.name }));
  layout.ops[layout.cursor - 1].time = Date.now();
}

// The layer at `from` (bottom first) moved to `to`.
function move(env: LayeringEnv, from: number, to: number): void {
  const { layout } = env.store;
  if (from === to || to < 0 || to >= layout.layers.length) return;
  doLayout(layout, env.store.frames, { type: "move", label: `move ${layout.layers[from].name}`, from, to });
  laidOut(env);
}

function remove(env: LayeringEnv, id: string): void {
  const { layout } = env.store;
  const slot = slotOf(layout, id);
  if (!slot) return;
  if (!canRemove(layout, id)) {
    env.showBanner.error(slot.kind === "mask" ? t("the set keeps one mask at least") : t("the set keeps one paint layer at least"));
    return;
  }
  doLayout(layout, env.store.frames, { type: "remove", label: `delete ${slot.name}`, slot: { ...slot }, at: indexOf(env, id), data: copiesOf(env, id) });
  laidOut(env, held(env));
}

async function mergeDown(env: LayeringEnv, id: string): Promise<void> {
  const { layout } = env.store;
  const upper = slotOf(layout, id);
  const lower = upper && mergeTarget(layout, id);
  if (!upper || !lower) {
    env.showBanner.error(t("merge down takes two shown layers of one kind"));
    return;
  }
  await loadAll(env);
  const data = new Map<number, MergedData>();
  env.store.frames.forEach((f, index) => {
    const up = layerIn(f, id);
    const low = layerIn(f, lower.id);
    data.set(index, { upper: up.data.slice(), lowerBefore: low.data.slice(), lowerAfter: mergedData(f, up, low) });
  });
  doLayout(layout, env.store.frames, { type: "merge", label: t("merge {name} down", { name: upper.name }), upper: { ...upper }, at: indexOf(env, id), lower: lower.id, data });
  laidOut(env, held(env));
}

// The layer back to how it starts on `frames`, one step on each.
function clear(env: LayeringEnv, id: string, frames: Frame[]): void {
  const slot = slotOf(env.store.layout, id);
  if (!slot) return;
  const changed: Frame[] = [];
  for (const f of frames) {
    const layer = layerOf(f, id);
    if (!layer) continue;
    const before = layersNow(f, [id]);
    layer.data = KINDS[layer.kind].initial(f);
    recordPatch(f, `clear ${slot.name}`, [id], fullRect(f), before);
    changed.push(f);
  }
  env.finishOps(changed);
}

// The layers a frame has something on, read once per state of the frame and the layout.
function painted(env: LayeringEnv, f: Frame): Set<string> {
  const key = f.version + ":" + env.store.layout.version;
  if (!f.painted || f.painted.key !== key) {
    f.painted = { key, ids: new Set(f.layers.filter((l) => !KINDS[l.kind].isDefault(f, l)).map((l) => l.id)) };
  }
  return f.painted.ids;
}

// The frames held that have something on the layer, by index.
function paintedFrames(env: LayeringEnv, id: string): Set<number> {
  const out = new Set<number>();
  env.store.frames.forEach((f, index) => painted(env, f).has(id) && out.add(index));
  return out;
}

export function makeLayering(env: LayeringEnv): Layering {
  const { layout } = env.store;
  return {
    choose: (id) => choose(env, id),
    add: (kind) => add(env, kind),
    duplicate: (id) => duplicate(env, id),
    rename: (id, name) => rename(env, id, name),
    toggle: (id) => {
      const slot = slotOf(layout, id);
      if (slot) setProps(env, id, { visible: !slot.visible }, `${slot.visible ? "hide" : "show"} ${slot.name}`);
    },
    fade: (id, opacity) => fade(env, id, opacity),
    move: (from, to) => move(env, from, to),
    remove: (id) => remove(env, id),
    mergeDown: (id) => mergeDown(env, id),
    clear: (id, frames) => clear(env, id, frames),
    // Step the active layer down (-1) or up (+1) the list.
    stepActive: (dir) => {
      const k = indexOf(env, layout.active) + dir;
      if (k >= 0 && k < layout.layers.length) choose(env, layout.layers[k].id);
    },
    paintedFrames: (id) => paintedFrames(env, id),
    paintedOn: (id) => paintedFrames(env, id).size,
    canRemove: (id) => canRemove(layout, id),
    canMerge: (id) => !!mergeTarget(layout, id),
  };
}
