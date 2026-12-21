// Putting on the level what its shelf offers (shelf.tsx): a picture as a prop or as a background layer,
// a character's slot. A picture goes through /levels/picture first, which answers it as a library
// entry. Each lands where it was let go; the first after a menu, where the menu was opened; else in
// the middle of the camera; a click's a tile further along while something stands there. Several can be asked for
// before the first is answered, so each builds on the level as it is then (`latest`).

import { useRef } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { readImageFile } from "../../shared/picker.js";
import { pictureSource, rememberPicture } from "../../shared/picturepicker.js";
import type { PictureSource } from "../../shared/picturepicker.js";
import type { HeldThing } from "../../shared/shelf_drag.js";
import { middleOf } from "./editor_acts.js";
import type { ActsView, LayerChanges, Picking } from "./editor_acts.js";
import type { LevelDoc } from "./editor_doc.js";
import type { LevelShelfTab } from "./menus.js";
import type { PlacedPicture } from "./picture.js";
import { propScale } from "./model.js";
import type { ItemKind, ItemPatch, Level, Point, Slot } from "./model.js";
import { t } from "../../lib/i18n.js";

const drawOf = (answer: PlacedPicture) => ({ image: api.library.imageUrl(answer.entry_id), w: answer.w, h: answer.h });

// The point, or as many tiles to its right as it takes to stand on nothing placed there before.
export function clearOf(level: Level, point: Point): Point {
  const taken = new Set([...level.props, ...level.sprites].map((thing) => `${thing.x},${thing.y}`));
  let x = point.x;
  while (taken.has(`${x},${point.y}`) && x + level.tile <= level.w) x += level.tile;
  return { x, y: point.y };
}

// A new background layer from a picture, behind the others, or a layer's new picture.
function useLayerPictures(areaId: string, doc: LevelDoc, ui: ActsView, layerChanges: LayerChanges) {
  const showBanner = useBanner();
  const save = (body: object, answer: PlacedPicture): Promise<{ id?: string } | void> =>
    api.catalog.backgrounds.save({ ...body, w: answer.w, h: answer.h, source: { kind: "library", ref: answer.entry_id } })
      .then((made) => { layerChanges.reloadLayers(); return made; })
      .catch((error) => { showBanner.error(error); });
  const addLayer = (answer: PlacedPicture): void => {
    const level = doc.latest.current as Level; // the shelf is drawn once the level is read
    const depth = Math.max(0, ...doc.layers.map((layer) => layer.depth + 1));
    save({ area_id: areaId, name: answer.name || t("layer"), type: "parallax", depth, tileable: answer.w < level.w }, answer)
      .then((made) => { ui.setView("layers"); if (made?.id) ui.setSelection({ kind: "layer", id: made.id }); });
  };
  return { addLayer, repaint: (id: string, answer: PlacedPicture) => { save({ id }, answer); } };
}

// The things put on the level: `spot` where one was let go, null for a click.
function useThingPuts(doc: LevelDoc, ui: ActsView) {
  const next = useRef<Point | null>(null);
  const placeFor = (spot: Point | null): Point => {
    const level = doc.latest.current as Level; // the shelf is drawn once the level is read
    if (spot) return spot;
    const point = next.current ?? middleOf(level, ui.cameraX);
    next.current = null;
    return clearOf(level, point);
  };
  const addProp = (answer: PlacedPicture, spot: Point | null): void => {
    const level = doc.latest.current as Level; // as above
    const props = [...level.props, { picture: answer.entry_id, name: answer.name || "", ...placeFor(spot), scale: propScale(answer.h, level.actor_h),
      flip: false, front: false, solid: false, draw: drawOf(answer) }];
    doc.change({ props }, true);
    ui.setSelection({ kind: "prop", index: props.length - 1 });
    ui.setView("things");
  };
  const addSprite = (slot: Slot, spot: Point | null = null): void => {
    const level = doc.latest.current as Level; // as above
    const sprites = [...level.sprites, { animation_id: slot.id, name: "", ...placeFor(spot), scale: 1, flip: false }];
    doc.change({ sprites }, true);
    ui.setSelection({ kind: "sprite", index: sprites.length - 1 });
    ui.setView("things");
  };
  return { next, addProp, addSprite };
}

type PatchItem = (kind: ItemKind, index: number, patch: ItemPatch) => void;

export function useLevelPuts(areaId: string, doc: LevelDoc, ui: ActsView, layerChanges: LayerChanges, patchItem: PatchItem) {
  const showBanner = useBanner();
  const { next, addProp, addSprite } = useThingPuts(doc, ui);
  const { addLayer, repaint } = useLayerPictures(areaId, doc, ui, layerChanges);
  const ask = (source: PictureSource, spot: Point | null): Promise<unknown> => {
    const isLayer = ui.shelf === "layer";
    return api.levels.picture({ area_id: areaId, ...source })
      .then((answer) => (isLayer ? addLayer(answer) : addProp(answer, spot)))
      .catch((error) => showBanner.error(error));
  };
  const putKept = (thing: { kind: string; id: string }, spot: Point | null = null): void => {
    ask(pictureSource({ ...thing, name: "" }), spot).then(() => rememberPicture(thing));
  };
  const putFile = (file: File): void => {
    readImageFile(file).then((read) => ask({ upload: { name: read.name, data: read.data } }, null)).catch((error) => showBanner.error(error));
  };
  const drop = (thing: HeldThing, spot: Point): void => {
    const slot = thing.what === "slot" ? doc.slotOf(thing.id) : null;
    if (slot) addSprite(slot, spot);
    else if (thing.what === "picture" && thing.kind) putKept({ kind: thing.kind, id: thing.id }, spot);
  };
  const openShelf = (tab: LevelShelfTab, point: Point): void => { next.current = point; ui.setShelf(tab); };
  // The picture chosen in the dialog, for the prop or the layer it was opened on.
  const replacePicture = (answer: PlacedPicture): void => {
    const { mode, index, id } = ui.picking as Picking; // the dialog answers only while open
    ui.setPicking(null);
    if (mode === "replace") patchItem("prop", index as number, { picture: answer.entry_id, draw: drawOf(answer) }); // a replace names its prop
    else repaint(id as string, answer); // and a layer's picture its layer
  };
  return { addSprite, putKept, putFile, drop, openShelf, replacePicture };
}
