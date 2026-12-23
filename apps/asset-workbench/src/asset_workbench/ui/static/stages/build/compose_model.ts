// Compose's document, edited as plain values: layers with keyed frames (see compose.py for the
// shape). Every function returns a new document and never touches the one it is given, so the
// stage can hand the old one to undo.

import { indexById, moved as movedIn } from "../../lib/collections.js";
import { t, tc } from "../../lib/i18n.js";
import { LAYER_NAME_MAX } from "./edit/model/layout.js";

const SLUG = /[^a-z0-9_-]+/g;

// A key: where a layer stands on one base frame, by the frame's file stem.
export type LayerKey = { dx?: number; dy?: number; rot?: number; opacity?: number; z?: "front" | "behind" };
export type Side = "front" | "behind";

// A layer as the page holds it: the server's ComposeLayer with every default filled, which is
// how the server answers it; the shadow's own fields only on a shadow.
export type Layer = {
  id: string; name?: string; set: string; use?: number[]; to: string; grip: string;
  mode: string; speed: number; start: number; at: number; before: string; after: string;
  between: string; missing: string; order: Side; flip: boolean; visible: boolean; lock: boolean;
  dx: number; dy: number; rot: number; blend: string; opacity: number;
  pin: Record<string, number | null>; frames: Record<string, LayerKey>;
  size?: number; softness?: number; shrink?: boolean;
};

// The layers document: the layers, the sheet animation they ride, and compose's own holds.
export type ComposeDoc = { layers: Layer[]; base?: string; holds?: Record<string, number> };

// Where one layer stands on one composed position, as the server's plan says (compose.py).
export type PlanRow = {
  child: number; file: number; x: number; y: number; rot: number; grip: number[]; size: number[];
  flip: boolean; z: Side; hand: number[]; keyed: boolean; missing: boolean;
  opacity?: number; blend?: string; shadow?: { width: number; height: number; softness: number };
};

// The plan: the base frame at each position, the canvas, and every layer's rows (null: hidden).
export type ComposeLayout = {
  length: number; base: number[]; canvas: { size: number[]; origin: number[] };
  layers: Record<string, (PlanRow | null)[]>; notes: string[];
};

type WireState = Answer<"getComposeState">;
// What compose reads from the server: the sets, the base, the gone layers and the plan.
export type ComposeData = Omit<WireState, "plan" | "document"> & { plan: ComposeLayout | null; document: ComposeDoc };
export type ComposeSet = WireState["sets"][number];
export type ComposeBase = WireState["base"];

// The state as the page reads it. The schema leaves a plan row's and a layer's defaulted fields
// optional; the server always fills them, so its answer is read as the page's types.
export const composeData = (state: WireState): ComposeData => state as unknown as ComposeData;

// A layer that is a drawn shadow under the base's feet, not pictures (see compose.py).
const SHADOW = "shadow:";
export const isShadow = (layer: Layer): boolean => layer.set === SHADOW;

// A blend's word on the page.
export const BLENDS: [string, () => string][] = [
  ["normal", () => t("normal")], ["add", () => tc("blend", "add")], ["multiply", () => t("multiply")],
];
export const blendWord = (blend: string): string => (BLENDS.find(([id]) => id === blend)?.[1] ?? (() => blend))();

// The document with composed position `position` (from 0) held for `ms` milliseconds; null lets
// it play as the base does again. Holds are compose's own: the sheet's animation keeps its timing.
export function held(doc: ComposeDoc, position: number, ms: number | null): ComposeDoc {
  const { [String(position)]: _, ...holds } = doc.holds || {};
  return { ...doc, holds: ms == null ? holds : { ...holds, [String(position)]: ms } };
}

// What a layer's source is called on the page: a sheet animation as "sheet › animation" (the
// open sheet's as `sheet`'s), pictures by their name, a frame set by its own.
export function sourceLabel(set: string, sheet = ""): string {
  if (set === SHADOW) return t("a shadow under the base");
  if (set.startsWith("image:")) return set.slice("image:".length);
  if (!set.startsWith("anim:")) return set;
  const rest = set.slice("anim:".length);
  const cut = rest.lastIndexOf(":");
  return cut < 0 ? `${sheet} › ${rest}` : `${rest.slice(0, cut)} › ${rest.slice(cut + 1)}`;
}

// The point of the base a layer rides until told: the hand, else the first there is.
export const defaultPoint = (points: string[]): string => (points.includes("hand") ? "hand" : points[0] || "hand");

// A layer for `set`, with an id no other layer has, riding the base's hand when it has one. A
// sheet animation is named after the animation and plays at its own timing.
export function newLayer(set: string, layers: { id: string }[], points: string[], use: number[] | null | undefined, point?: string): Layer {
  const id = freeId(sourceLabel(set).split(" › ").pop()!, layers); // split always gives one part
  return {
    id, set, ...(use ? { use } : {}), to: point || defaultPoint(points), grip: "pivot",
    mode: set.startsWith("anim:") ? "time" : "fit", speed: 1, start: 0, at: 0, before: "first", after: "first",
    between: "linear", missing: "hold", order: "front", flip: false, visible: true, lock: false,
    dx: 0, dy: 0, rot: 0, blend: "normal", opacity: 100, pin: {}, frames: {},
  };
}

// A shadow under the base: behind it, as wide as two thirds of what the base draws, a little
// soft, smaller as the feet rise.
export function newShadow(layers: Layer[]): Layer {
  return {
    ...newLayer(SHADOW, layers, [], null, "pivot"), id: freeId("shadow", layers), to: "pivot",
    order: "behind", size: 66, softness: 4, shrink: true,
  };
}

// A layer's id from a name, free among the layers: "Iron Sword" -> "iron-sword", "iron-sword-2".
export function freeId(name: string, layers: { id: string }[]): string {
  const stem = name.toLowerCase().replace(SLUG, "-").replace(/^[^a-z]+/, "").replace(/-+$/, "").slice(0, 20) || "layer";
  let id = stem;
  for (let n = 2; layers.some((layer) => layer.id === id); n++) id = `${stem}-${n}`;
  return id;
}

// The same layer again, keys and all, under a new id, right above it.
export function duplicate(layer: Layer, layers: Layer[]): { copy: Layer; layers: Layer[] } {
  const copy = { ...layer, id: freeId(layer.id, layers), frames: { ...layer.frames }, pin: { ...layer.pin } };
  if (layer.name) copy.name = `${layer.name} copy`.slice(0, LAYER_NAME_MAX);
  const at = layers.indexOf(layer) + 1;
  return { copy, layers: [...layers.slice(0, at), copy, ...layers.slice(at)] };
}

// ---- the stack (canvas 5B): one list, the base a row in it ----------------------------------

// The layers are drawn first to last, the behind ones before the base and the front ones after
// (compose.py keeps them so); the strip lists them top first with the base between. `BASE` is
// the base's row: no layer may have it as an id.
export const BASE = "@base";

// What the page calls a layer: its name, else its id (which stays its key).
export const nameOf = (layer: { id: string; name?: string }): string => layer.name || layer.id;

// The ids top first, the base among them.
function stackOf(layers: Layer[]): string[] {
  const side = (isBehind: boolean) => layers.filter((layer) => (layer.order === "behind") === isBehind).reverse().map((layer) => layer.id);
  return [...side(false), BASE, ...side(true)];
}

// The layers in the order `ids` (top first, the base among them) puts them: each on the side of
// the base it stands on, the list bottom first.
export function restacked(layers: Layer[], ids: string[]): Layer[] {
  const cut = ids.indexOf(BASE);
  const byId = indexById(layers);
  return ids
    .map((id, at) => ({ layer: byId.get(id), order: (at < cut ? "front" : "behind") as Side }))
    .flatMap(({ layer, order }) => (layer ? [layer.order === order ? layer : { ...layer, order }] : []))
    .reverse();
}

// The row at `from` (top first, the base counted) moved to `to`.
export function moved(layers: Layer[], from: number, to: number): Layer[] {
  return restacked(layers, movedIn(stackOf(layers), from, to));
}

// A layer at the top of the stack, or right under the base.
export function toFront(layers: Layer[], id: string): Layer[] {
  return restacked(layers, [id, ...stackOf(layers).filter((other) => other !== id)]);
}
export function behindBase(layers: Layer[], id: string): Layer[] {
  const ids = stackOf(layers).filter((other) => other !== id);
  ids.splice(ids.indexOf(BASE) + 1, 0, id);
  return restacked(layers, ids);
}

// How many frames a layer draws from its set: the window, or the whole set.
export const framesOf = (layer: Layer, set: { count: number } | null | undefined): number =>
  (layer.use ? layer.use[1] - layer.use[0] + 1 : set ? set.count : 0);

// The window [first, last] of a set, with what counted its frames kept inside it. [0, n-1] is the whole set.
export function windowed(layer: Layer, count: number, first: number, last: number): Partial<Layer> {
  const isWhole = first === 0 && last === count - 1;
  const size = last - first + 1;
  const pin = Object.fromEntries(Object.entries(layer.pin).filter(([, shown]) => shown === null || shown < size));
  return { use: isWhole ? undefined : [first, last], start: Math.min(layer.start, size - 1), pin };
}

export const mapLayer = (doc: ComposeDoc, id: string, change: Partial<Layer>): ComposeDoc => ({
  ...doc,
  layers: doc.layers.map((layer) => (layer.id === id ? { ...layer, ...change } : layer)),
});

// The frames a change reaches: this one, from here on, or all of them.
export function reach(scope: string, index: number, stems: string[]): string[] {
  if (scope === "all") return stems;
  if (scope === "from") return stems.slice(index);
  return [stems[index]];
}

export function keyed(layer: Layer, stems: string[], change: LayerKey): Layer {
  const frames = { ...layer.frames };
  for (const stem of stems) frames[stem] = { ...frames[stem], ...change };
  return { ...layer, frames };
}

export function unkeyed(layer: Layer, stems: string[]): Layer {
  const frames = { ...layer.frames };
  for (const stem of stems) delete frames[stem];
  return { ...layer, frames };
}

// A placement: the offset from the hand and the turn.
export type Offset = { dx: number; dy: number; rot: number };

// Where a plan row stands against its hand: the offset and turn a key would hold to put it there.
export function offsetOf(row: PlanRow | null | undefined): Offset {
  if (!row) return { dx: 0, dy: 0, rot: 0 };
  return {
    dx: Math.round(row.x + row.grip[0] - row.hand[0]),
    dy: Math.round(row.y + row.grip[1] - row.hand[1]),
    rot: Math.round(row.rot),
  };
}

export const label = (key: Offset | null): string =>
  (key ? `${key.dx >= 0 ? "+" : "−"}${Math.abs(key.dx)},${key.dy >= 0 ? "+" : "−"}${Math.abs(key.dy)}` : "");
