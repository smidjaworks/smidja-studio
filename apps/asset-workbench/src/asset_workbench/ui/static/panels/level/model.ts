// The levels place's shapes (levels.tsx, editor.tsx and their parts): the level as the editor holds
// it, what is selected, and the pure changes the editor makes to a level's lists.

import { moved } from "../../lib/collections.js";
import { joined, sizeText } from "../../lib/format.js";
import { t, tn } from "../../lib/i18n.js";
import type { Point } from "../../lib/pointer.js";

export type LevelView = Schema<"LevelView">;
export type Slot = Schema<"LevelSlot">;
export type SlotDraw = Schema<"SlotDrawing">;
export type Layer = Schema<"LevelLayer">;
export type Sprite = Schema<"LevelSprite">;
export type Marker = Schema<"LevelMarker">;
export type TileLayer = Schema<"LevelTileLayer">;
// A cell of a tile layer: [x, y, tile x, tile y], in tiles.
export type Cell = number[];
// A prop's picture, as the page draws it (the server adds it; a save leaves it out).
type PropDraw = { image: string; w: number; h: number };
export type Prop = Schema<"LevelProp"> & { draw?: PropDraw | null };
// The level as the editor holds it: the sprites without their slots, the props with their pictures.
export type Level = Omit<Schema<"Level">, "props"> & { props: Prop[] };
export type LevelPatch = Partial<Level>;

// The least and the most each number may be, as the server holds them (`actor_h` is how tall a
// character stands; a tileset's tile and a seam's strip are measured in their own picture).
export type Range = readonly [min: number, max: number];
export const LEVEL_SIZE: Range = [16, 65536];
export const VIEW_SIZE: Range = [16, 8192];
export const TILE_SIZE: Range = [4, 256];
export const ACTOR_HEIGHT: Range = [4, 2048];
export const BUDGET_MB: Range = [1, 65536];
export const SOURCE_TILE: Range = [1, 1024];
export const SEAM_STRIP: Range = [4, 1024];
export const SPRITE_SCALE: Range = [0.05, 20];
export const PROP_SCALE: Range = [0.01, 20];

// What is placed on the level and moved, nudged, duplicated or removed by key.
export type ThingKind = "sprite" | "prop" | "marker";
// What a list of the level holds.
export type ItemKind = ThingKind | "tiles";
export type Selection = { kind: ItemKind; index: number } | { kind: "layer"; id: string } | null;
export type { Point };
// A block of the tileset picked in the palette, in tiles.
export type Stamp = { tx: number; ty: number; w: number; h: number };
// A list's item, as a patch to it sees it.
export type Item = Sprite | Prop | Marker | TileLayer;
export type ItemPatch = Partial<Sprite> | Partial<Prop> | Partial<Marker> | Partial<TileLayer>;
type ListKey = "sprites" | "props" | "markers" | "tiles";

const THINGS = new Set<string>(["sprite", "prop", "marker"]);
export const isThing = (kind: string | undefined): kind is ThingKind => !!kind && THINGS.has(kind);

export const listOf = (kind: ItemKind): ListKey => ({ sprite: "sprites", prop: "props", tiles: "tiles" } as const)[kind as "sprite"] || "markers"; // a marker is the rest
export const itemsOf = (level: Level, kind: ItemKind): Item[] => level[listOf(kind)];

// A level in a line: its size, how many screens wide, its tiles.
export const levelFacts = (level: Pick<Level, "w" | "h" | "view_w" | "tile">): string => joined(sizeText(level.w, level.h),
  tn(Math.ceil(level.w / level.view_w), "{n} screen", "{n} screens"), t("{n} px tiles", { n: level.tile }));

// How far right the camera goes: to the level's end, and nowhere in one narrower than the view.
export const cameraMax = (level: Pick<Level, "w" | "view_w">): number => Math.max(0, level.w - level.view_w);

// The marker play starts from: the one called spawn, else the first.
export const spawnMarker = (level: Pick<Level, "markers">): Marker | undefined =>
  level.markers.find((marker) => marker.name.toLowerCase() === "spawn") || level.markers[0];

// A new tile layer's name: ground, platforms, decor, then numbered.
export const tileName = (taken: Set<string>): string => ["ground", "platforms", "decor"].find((name) => !taken.has(name)) || `tiles ${taken.size + 1}`;

// A prop's first scale: as tall as a character stands at most, so a 1024 px render is not a wall.
export const propScale = (h: number, actorH: number): number => (h > actorH * 2 ? Math.max(PROP_SCALE[0], Math.round((actorH * 2 / h) * 100) / 100) : 1);

// A new marker's name: spawn, exit, then numbered.
export function markerName(markers: Marker[]): string {
  const taken = new Set(markers.map((marker) => marker.name));
  return !taken.has("spawn") ? "spawn" : !taken.has("exit") ? "exit" : `marker ${markers.length + 1}`;
}

// The list with one item patched.
export const patched = <T>(list: T[], index: number, patch: Partial<T>): T[] => list.map((item, at) => (at === index ? { ...item, ...patch } : item));

// A copy a tile to the right, drawn just over the original; a marker's copy is named apart.
export function withCopy(level: Level, kind: ItemKind, index: number): Item[] {
  const list = itemsOf(level, kind) as (Item & Point)[]; // a duplicated thing has a place
  const item = list[index];
  const copy = { ...item, x: Math.min(level.w, item.x + level.tile) };
  if (kind === "marker") copy.name = `${item.name} 2`;
  return [...list.slice(0, index + 1), copy, ...list.slice(index + 1)];
}

// One step nearer the front (`by` 1) or the back (-1) among what is drawn with it: a prop passes
// only props on its side of the characters. Null when it is already at the end.
export function restacked(level: Level, kind: ItemKind, index: number, by: number): { list: Item[]; to: number } | null {
  const list = itemsOf(level, kind);
  const isFront = (at: number): boolean => !!(list[at] as Prop).front; // only a prop has a side
  let to = index + by;
  if (kind === "prop") while (to >= 0 && to < list.length && isFront(to) !== isFront(index)) to += by;
  if (to < 0 || to >= list.length) return null;
  const next = [...list];
  [next[index], next[to]] = [next[to], next[index]];
  return { list: next, to };
}

// A drag in the list among the layers of one side ("front" or "behind"), positions in the order
// shown (front first): the new depths, as [id, depth] for each layer that moves.
export function layerDepths(layers: Layer[], group: "front" | "behind", from: number, to: number): [string, number][] {
  const shown = layers.filter((layer) => layer.drawn && layer.front === (group === "front")).reverse();
  const backToFront = moved(shown, from, to).reverse();
  const depths = backToFront.map((layer) => layer.depth).sort((a, b) => a - b);
  let last = -Infinity;
  const changed: [string, number][] = [];
  backToFront.forEach((layer, at) => {
    const depth = Math.max(depths[at], last + 1);
    last = depth;
    if (depth !== layer.depth) changed.push([layer.id, depth]);
  });
  return changed;
}

// A drag among the props of one side, positions in the order shown (front first).
export function propsReordered(props: Prop[], isFront: boolean, from: number, to: number): Prop[] {
  const places = props.map((prop, at) => [prop, at] as const).filter(([prop]) => !!prop.front === isFront).map(([, at]) => at);
  const order = moved(places.map((at) => props[at]).reverse(), from, to).reverse();
  const next = [...props];
  places.forEach((at, k) => { next[at] = order[k]; });
  return next;
}
