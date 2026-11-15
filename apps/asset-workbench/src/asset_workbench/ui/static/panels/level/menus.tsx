// The level editor's right-click menus (canvas 2026-10-25, boards 1 and 2), shown by the shared
// ContextMenu: on the level, what can be added where it was pressed; on a thing or a row of the
// list, what can be done to it. A builder returns `{ label, head, items }`, ContextMenu's props; an
// item carries its `run`. Nothing here is an action of its own: `acts` are the editor's.

import type { ComponentType, JSX } from "preact";
import { IconArrowDown, IconArrowUp, IconColumns, IconCopy, IconCrosshair, IconEye, IconEyeOff, IconGrid, IconHand, IconImage, IconLayers, IconPin, IconRect, IconTrash } from "../../ui/icons.js";
import type { IconProps } from "../../ui/icons.js";
import type { ItemKind, ItemPatch, Layer, Point, Prop, Sprite, ThingKind, TileLayer } from "./model.js";
import { t, tw, tc } from "../../lib/i18n.js";

// A menu row and what it does.
export type RunItem = Exclude<MenuItem, "divider"> & { run: () => void };
type Row = RunItem | "divider";
export type Menu = { label: string; head: JSX.Element; items: Row[] };
// A picture to choose: for a new prop or layer (at a point), a prop's (by index) or a layer's (by id).
export type PictureMode = "prop" | "layer" | "replace" | "layer-picture";

// What the menus ask of the editor.
export type LevelActs = {
  pickPicture: (mode: PictureMode, extra?: Point | { index: number } | { id: string }) => void;
  addCharacter: (point?: Point) => void;
  addMarker: (point?: Point) => void;
  addTiles: () => void;
  cameraTo: (x: number) => void;
  ownerOf: (sprite: Sprite) => string;
  duplicate: (kind: ItemKind, index: number) => void;
  restack: (kind: ItemKind, index: number, by: number) => void;
  patch: (kind: ItemKind, index: number, patch: ItemPatch) => void;
  remove: (kind: ItemKind, index: number) => void;
  isHidden: (key: string) => boolean;
  toggle: (key: string) => void;
  layerFront: (id: string, isFront: boolean) => void;
};

// Runs the row picked.
export const runItem = (items: Row[], id: string): void => items.find((item): item is RunItem => item !== "divider" && item.id === id)?.run();

const icon = (Icon: ComponentType<IconProps>): JSX.Element => <Icon size="md" />;

// The rows without the falsy ones, and no divider first, last or twice.
function tidy(items: (Row | false | null | undefined)[]): Row[] {
  const out: Row[] = [];
  for (const item of items) {
    if (!item) continue;
    if (item === "divider" && (!out.length || out[out.length - 1] === "divider")) continue;
    out.push(item);
  }
  while (out[out.length - 1] === "divider") out.pop();
  return out;
}

// What can be added: the "+ add" button's list and the level menu's, `at` the point it goes to.
export function addItems(acts: LevelActs, at: Point): RunItem[] {
  return [
    { id: "prop", label: t("prop…"), icon: icon(IconImage), run: () => acts.pickPicture("prop", at) },
    { id: "character", label: t("character or NPC…"), icon: icon(IconHand), run: () => acts.addCharacter(at) },
    { id: "layer", label: t("background layer…"), icon: icon(IconLayers), run: () => acts.pickPicture("layer", at) },
    { id: "marker", label: tc("level", "marker"), icon: icon(IconPin), run: () => acts.addMarker(at) },
    { id: "tiles", label: t("tile layer"), icon: icon(IconGrid), run: () => acts.addTiles() },
  ];
}

// On the level itself, where it was pressed: add there, or move the camera there.
export function levelMenu(point: Point, acts: LevelActs): Menu {
  return {
    label: t("add to the level"),
    head: <span>{t("add here")} · {point.x}, {point.y}</span>,
    items: tidy([...addItems(acts, point), "divider", { id: "camera", label: t("move the camera here"), icon: icon(IconCrosshair), run: () => acts.cameraTo(point.x) }]),
  };
}

// A prop's own rows: its side, whether it is stood on, its picture.
function propRows(index: number, prop: Prop, acts: LevelActs): Row[] {
  return [
    "divider",
    { id: "front", label: t("in front of the characters"), icon: icon(IconLayers), on: prop.front, run: () => acts.patch("prop", index, { front: !prop.front }) },
    { id: "solid", label: t("solid: stood on"), icon: icon(IconRect), on: prop.solid, run: () => acts.patch("prop", index, { solid: !prop.solid }) },
    { id: "picture", label: t("replace the picture…"), icon: icon(IconImage), run: () => acts.pickPicture("replace", { index }) },
  ];
}

type Thing = { name: string; flip?: boolean };

// On a sprite, a prop or a marker (on the level or in the list).
export function thingMenu(kind: ThingKind, index: number, thing: Thing, acts: LevelActs): Menu {
  const word = kind === "sprite" ? t("character") : kind === "prop" ? t("prop") : tc("level", "marker");
  const name = thing.name || (kind === "sprite" ? acts.ownerOf(thing as Sprite) : word); // a sprite's thing is a sprite
  const isPlaced = kind === "sprite" || kind === "prop";
  return {
    label: name,
    head: <span>{name} · {word}</span>,
    items: tidy([
      { id: "duplicate", label: t("duplicate"), icon: icon(IconCopy), key: "ctrl+d", run: () => acts.duplicate(kind, index) },
      isPlaced && { id: "forward", label: t("bring forward"), icon: icon(IconArrowUp), key: "]", run: () => acts.restack(kind, index, 1) },
      isPlaced && { id: "back", label: t("send back"), icon: icon(IconArrowDown), key: "[", run: () => acts.restack(kind, index, -1) },
      isPlaced && { id: "flip", label: t("flip"), icon: icon(IconColumns), key: "h", on: thing.flip, run: () => acts.patch(kind, index, { flip: !thing.flip }) },
      ...(kind === "prop" ? propRows(index, thing as Prop, acts) : []), // a prop's thing is a prop
      "divider",
      { id: "remove", label: t("remove from the level"), icon: icon(IconTrash), key: "del", danger: true, run: () => acts.remove(kind, index) },
    ]),
  };
}

// On a background layer in the list.
export function layerMenu(id: string, layer: Layer, acts: LevelActs): Menu {
  const isHidden = acts.isHidden(id);
  return {
    label: layer.name,
    head: <span>{layer.name} · {layer.drawn ? (layer.front ? t("in front") : t("behind")) : tw(layer.type)}</span>,
    items: tidy([
      layer.drawn && { id: "eye", label: isHidden ? t("show") : t("hide"), icon: icon(isHidden ? IconEye : IconEyeOff), run: () => acts.toggle(id) },
      layer.drawn && { id: "front", label: layer.front ? t("move behind the play plane") : t("move in front of the play plane"),
        icon: icon(layer.front ? IconArrowDown : IconArrowUp), run: () => acts.layerFront(id, !layer.front) },
      { id: "picture", label: layer.image ? t("replace the picture…") : t("choose a picture…"), icon: icon(IconImage),
        run: () => acts.pickPicture("layer-picture", { id }) },
    ]),
  };
}

// On a tile layer in the list.
export function tilesMenu(index: number, layer: TileLayer, acts: LevelActs): Menu {
  const key = `tiles:${index}`;
  const isHidden = acts.isHidden(key);
  return {
    label: layer.name,
    head: <span>{layer.name} · {t("tile layer")}</span>,
    items: tidy([
      { id: "eye", label: isHidden ? t("show") : t("hide"), icon: icon(isHidden ? IconEye : IconEyeOff), run: () => acts.toggle(key) },
      "divider",
      { id: "remove", label: t("remove the tile layer"), icon: icon(IconTrash), danger: true, run: () => acts.remove("tiles", index) },
    ]),
  };
}
