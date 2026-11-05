// What the level editor does to its level (editor.tsx): add, patch, duplicate, restack, reorder and
// remove what is in it, place a picture chosen in the dialog, paint a tile layer's cells. The menus,
// the + add button, ctrl+K and the keys all call these `acts`.

import * as api from "../../lib/api.js";
import { moved, toggled } from "../../lib/collections.js";
import { useBanner } from "../../ui/banner.js";
import { cellList, cellMap } from "./tiles_paint.js";
import type { Bounds, CellMap } from "./tiles_paint.js";
import { itemsOf, layerDepths, listOf, markerName, patched, propScale, propsReordered, restacked, tileName, withCopy } from "./model.js";
import type { ItemKind, ItemPatch, Level, Point, Prop, Selection, Slot } from "./model.js";
import type { LevelActs, PictureMode } from "./menus.js";
import type { PlacedPicture } from "./picture.js";
import type { LevelDoc } from "./editor_doc.js";
import type { ListView } from "./list.js";
import { t } from "../../lib/i18n.js";

// The picture dialog, open for one of the modes: a new prop or layer at a point, a prop's or a layer's.
export type Picking = { mode: PictureMode; at?: Point; index?: number; id?: string };
// The character drawer, open to add at a point.
export type Adding = { at?: Point };

// What the editor shows, as the acts change it.
export type ActsView = {
  selection: Selection; setSelection: (selection: Selection) => void; setView: (view: ListView) => void;
  hidden: Set<string>; setHidden: (hidden: Set<string>) => void; cameraX: number; setCameraX: (x: number) => void;
  picking: Picking | null; setPicking: (picking: Picking | null) => void; adding: Adding | null; setAdding: (adding: Adding | null) => void;
  paintIndex: number;
};

type LayerChanges = { changeLayer: (id: string, patch: Partial<Schema<"LevelLayer">>) => void; reloadLayers: () => Promise<unknown> };

// Where something added without a point goes: the middle of the camera, two tiles up from the bottom.
export const middleOf = (level: Level, cameraX: number): Point => ({ x: Math.round(cameraX + level.view_w / 2), y: Math.max(0, level.h - level.tile * 2) });

// The level's lists, changed: patched, without an item, with a copy, restacked, with something added.
function useItemChanges(doc: LevelDoc, ui: ActsView) {
  const level = doc.level as Level; // the acts run once the level is read
  const patchItem = (kind: ItemKind, index: number, patch: ItemPatch): void => {
    doc.change({ [listOf(kind)]: patched(itemsOf(level, kind) as ItemPatch[], index, patch) });
  };
  const removeItem = (kind: ItemKind, index: number): void => {
    doc.change({ [listOf(kind)]: itemsOf(level, kind).filter((_, at) => at !== index) });
    ui.setSelection(null);
  };
  const duplicate = (kind: ItemKind, index: number): void => {
    doc.change({ [listOf(kind)]: withCopy(level, kind, index) });
    ui.setSelection({ kind, index: index + 1 });
  };
  const restack = (kind: ItemKind, index: number, by: number): void => {
    const done = restacked(level, kind, index, by);
    if (!done) return;
    doc.change({ [listOf(kind)]: done.list });
    ui.setSelection({ kind, index: done.to });
  };
  return { patchItem, removeItem, duplicate, restack };
}

// Adding to the level: a character from a slot, a marker, a tile layer.
function useAdds(doc: LevelDoc, ui: ActsView) {
  const level = doc.level as Level; // the acts run once the level is read
  const at = (): Point => middleOf(level, ui.cameraX);
  const addSprite = (slot: Slot): void => {
    const sprites = [...level.sprites, { animation_id: slot.id, name: "", ...(ui.adding?.at || at()), scale: 1, flip: false }];
    doc.change({ sprites });
    ui.setSelection({ kind: "sprite", index: sprites.length - 1 });
    ui.setView("things");
    ui.setAdding(null);
  };
  const addMarker = (point: Point = at()): void => {
    const markers = [...level.markers, { name: markerName(level.markers), x: point.x, y: point.y }];
    doc.change({ markers });
    ui.setSelection({ kind: "marker", index: markers.length - 1 });
    ui.setView("markers");
  };
  const addTiles = (): void => {
    const tilesets = doc.layers.filter((layer) => layer.type === "tileset");
    const tiles = [...level.tiles, {
      name: tileName(new Set(level.tiles.map((layer) => layer.name))), tileset_id: tilesets[0]?.id || null, src: level.tile,
      collision: "solid" as const, cells: [], solid: [],
    }];
    doc.change({ tiles });
    ui.setSelection({ kind: "tiles", index: tiles.length - 1 });
  };
  return { at, addSprite, addMarker, addTiles };
}

// A picture chosen in the dialog, now a library entry, placed as `picking` says: a new prop, a
// prop's new picture, a new background layer, or a layer's new picture.
function usePlacePicture(areaId: string, doc: LevelDoc, ui: ActsView, layerChanges: LayerChanges, patchItem: (kind: ItemKind, index: number, patch: ItemPatch) => void) {
  const showBanner = useBanner();
  const placeProp = (answer: PlacedPicture, point: Point, draw: Prop["draw"]): void => {
    const level = doc.level as Level; // a picture is placed once the level is read
    const props = [...level.props, { picture: answer.entry_id, name: answer.name || "", x: point.x, y: point.y, scale: propScale(answer.h, level.actor_h), flip: false, front: false, solid: false, draw }];
    doc.change({ props });
    ui.setSelection({ kind: "prop", index: props.length - 1 });
    ui.setView("things");
  };
  const placeLayer = (answer: PlacedPicture, picking: Picking): void => {
    const level = doc.level as Level; // a picture is placed once the level is read
    const body = picking.mode === "layer"
      ? { area_id: areaId, name: answer.name || t("layer"), type: "parallax" as const, depth: Math.max(0, ...doc.layers.map((layer) => layer.depth + 1)), w: answer.w, h: answer.h, tileable: answer.w < level.w }
      : { id: picking.id, w: answer.w, h: answer.h };
    api.catalog.backgrounds.save({ ...body, source: { kind: "library", ref: answer.entry_id } })
      .then((made) => {
        layerChanges.reloadLayers();
        if (picking.mode === "layer") { ui.setView("layers"); if (made?.id) ui.setSelection({ kind: "layer", id: made.id }); }
      })
      .catch((e) => showBanner.error(e));
  };
  return (answer: PlacedPicture): void => {
    const picking = ui.picking as Picking; // the dialog answers only while open
    const draw = { image: api.library.imageUrl(answer.entry_id), w: answer.w, h: answer.h };
    ui.setPicking(null);
    if (picking.mode === "prop") placeProp(answer, picking.at || middleOf(doc.level as Level, ui.cameraX), draw); // as above
    else if (picking.mode === "replace") patchItem("prop", picking.index as number, { picture: answer.entry_id, draw }); // a replace names its prop
    else placeLayer(answer, picking);
  };
}

// A drag in the list, positions in the order shown (front first): layers by depth, tile layers and
// props by their order in the level.
function useReorder(doc: LevelDoc, ui: ActsView, layerChanges: LayerChanges) {
  const showBanner = useBanner();
  return (group: string, from: number, to: number): void => {
    const level = doc.level as Level; // the list is drawn once the level is read
    if (group === "front" || group === "behind") {
      const changed = layerDepths(doc.layers, group, from, to);
      if (!changed.length) return;
      const depths = new Map(changed);
      doc.setLayers(doc.layers.map((layer) => (depths.has(layer.id) ? { ...layer, depth: depths.get(layer.id) as number } : layer)).sort((a, b) => a.depth - b.depth)); // has() said so
      Promise.all(changed.map(([id, depth]) => api.catalog.backgrounds.save({ id, depth })))
        .then(layerChanges.reloadLayers).catch((e) => showBanner.error(e));
    } else if (group === "tiles") {
      doc.change({ tiles: moved([...level.tiles].reverse(), from, to).reverse() });
      if (ui.selection?.kind === "tiles") ui.setSelection(null);
    } else {
      doc.change({ props: propsReordered(level.props, group === "props-front", from, to) });
      if (ui.selection?.kind === "prop") ui.setSelection(null);
    }
  };
}

export function useLevelActs(areaId: string, doc: LevelDoc, ui: ActsView, layerChanges: LayerChanges) {
  const items = useItemChanges(doc, ui);
  const adds = useAdds(doc, ui);
  const placed = usePlacePicture(areaId, doc, ui, layerChanges, items.patchItem);
  const reorder = useReorder(doc, ui, layerChanges);
  // A paint tool's change to the selected tile layer's cells; saved when the stroke ends.
  const editCells = (edit: (map: CellMap, bounds: Bounds) => void): void => doc.setLevel((now) => {
    const current = now as Level; // painting needs a level
    const map = cellMap(current.tiles[ui.paintIndex].cells);
    edit(map, { columns: Math.ceil(current.w / current.tile), rows: Math.ceil(current.h / current.tile) });
    return { ...current, tiles: current.tiles.map((layer, at) => (at === ui.paintIndex ? { ...layer, cells: cellList(map) } : layer)) };
  });
  const toggle = (key: string): void => ui.setHidden(toggled(ui.hidden, key));
  const level = doc.level as Level; // the acts run once the level is read
  const acts: LevelActs = {
    pickPicture: (mode, extra) => ui.setPicking({ mode, ...(mode === "prop" || mode === "layer" ? { at: extra as Point | undefined } : extra) }), // a new prop or layer gets a point
    addCharacter: (point) => ui.setAdding({ at: point }),
    addMarker: adds.addMarker,
    addTiles: () => { adds.addTiles(); ui.setView("layers"); },
    cameraTo: (x) => ui.setCameraX(Math.max(0, Math.min(level.w - level.view_w, Math.round(x - level.view_w / 2)))),
    ownerOf: (sprite) => doc.slotOf(sprite.animation_id)?.owner || t("character"),
    duplicate: items.duplicate,
    restack: items.restack,
    patch: items.patchItem,
    remove: items.removeItem,
    isHidden: (key) => ui.hidden.has(key),
    toggle,
    layerFront: (id, isFront) => layerChanges.changeLayer(id, { type: isFront ? "overlay" : "parallax", front: isFront }),
  };
  return { ...items, ...adds, placed, reorder, editCells, toggle, acts };
}

export type LevelEdits = ReturnType<typeof useLevelActs>;
