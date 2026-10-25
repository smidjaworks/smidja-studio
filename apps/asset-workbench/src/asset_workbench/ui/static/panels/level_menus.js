"use strict";

// The level editor's right-click menus (canvas 2026-10-25, boards 1 and 2), shown by the shared
// ContextMenu: on the level, what can be added where it was pressed; on a thing or a row of the
// list, what can be done to it. A builder returns `{ label, head, items }`, ContextMenu's props; an
// item carries its `run`. Nothing here is an action of its own: `acts` are the editor's.

import { html } from "../lib/html.js";
import { IconCopy, IconGrid, IconHand, IconImage, IconLayers, IconPin, IconTrash } from "../ui/icons.js";

const icon = (Icon) => Icon && html`<${Icon} size=${14} />`;

const tidy = (items) => {
  const out = [];
  for (const item of items.filter(Boolean)) {
    if (item === "divider" && (!out.length || out[out.length - 1] === "divider")) continue;
    out.push(item);
  }
  while (out[out.length - 1] === "divider") out.pop();
  return out;
};

// What can be added: the "+ add" button's list and the level menu's, `at` the point it goes to.
export function addItems(acts, at) {
  return [
    { id: "prop", label: "prop…", icon: icon(IconImage), run: () => acts.pickPicture("prop", at) },
    { id: "character", label: "character or NPC…", icon: icon(IconHand), run: () => acts.addCharacter(at) },
    { id: "layer", label: "background layer…", icon: icon(IconLayers), run: () => acts.pickPicture("layer", at) },
    { id: "marker", label: "marker", icon: icon(IconPin), run: () => acts.addMarker(at) },
    { id: "tiles", label: "tile layer", icon: icon(IconGrid), run: () => acts.addTiles() },
  ];
}

// On the level itself, where it was pressed: add there, or move the camera there.
export function levelMenu(point, acts) {
  return {
    label: "add to the level",
    head: html`<span>add here · ${point.x}, ${point.y}</span>`,
    items: tidy([...addItems(acts, point), "divider", { id: "camera", label: "move the camera here", run: () => acts.cameraTo(point.x) }]),
  };
}

// On a sprite, a prop or a marker (on the level or in the list).
export function thingMenu(kind, index, thing, acts) {
  const name = thing.name || (kind === "sprite" ? acts.ownerOf(thing) : kind);
  const placed = kind === "sprite" || kind === "prop";
  return {
    label: name,
    head: html`<span>${name} · ${kind === "sprite" ? "character" : kind}</span>`,
    items: tidy([
      { id: "duplicate", label: "duplicate", icon: icon(IconCopy), key: "ctrl+d", run: () => acts.duplicate(kind, index) },
      placed && { id: "forward", label: "bring forward", key: "]", run: () => acts.restack(kind, index, 1) },
      placed && { id: "back", label: "send back", key: "[", run: () => acts.restack(kind, index, -1) },
      placed && { id: "flip", label: "flip", key: "h", on: thing.flip, run: () => acts.patch(kind, index, { flip: !thing.flip }) },
      kind === "prop" && "divider",
      kind === "prop" && { id: "front", label: "in front of the characters", on: thing.front, run: () => acts.patch(kind, index, { front: !thing.front }) },
      kind === "prop" && { id: "solid", label: "solid: stood on", on: thing.solid, run: () => acts.patch(kind, index, { solid: !thing.solid }) },
      kind === "prop" && { id: "picture", label: "replace the picture…", icon: icon(IconImage), run: () => acts.pickPicture("replace", { index }) },
      "divider",
      { id: "remove", label: "remove from the level", icon: icon(IconTrash), key: "del", danger: true, run: () => acts.remove(kind, index) },
    ]),
  };
}

// On a layer or a tile layer in the list.
export function layerMenu(kind, key, layer, acts) {
  const hidden = acts.isHidden(kind === "tiles" ? `tiles:${key}` : key);
  return {
    label: layer.name,
    head: html`<span>${layer.name} · ${kind === "tiles" ? "tile layer" : layer.drawn ? (layer.front ? "in front" : "behind") : layer.type}</span>`,
    items: tidy([
      (kind === "tiles" || layer.drawn) && { id: "eye", label: hidden ? "show" : "hide", run: () => acts.toggle(kind === "tiles" ? `tiles:${key}` : key) },
      kind === "layer" && layer.drawn && { id: "front", label: layer.front ? "move behind the play plane" : "move in front of the play plane",
        run: () => acts.layerFront(key, !layer.front) },
      kind === "layer" && { id: "picture", label: layer.image ? "replace the picture…" : "choose a picture…", icon: icon(IconImage),
        run: () => acts.pickPicture("layer-picture", { id: key }) },
      kind === "tiles" && "divider",
      kind === "tiles" && { id: "remove", label: "remove the tile layer", icon: icon(IconTrash), danger: true, run: () => acts.remove("tiles", key) },
    ]),
  };
}
