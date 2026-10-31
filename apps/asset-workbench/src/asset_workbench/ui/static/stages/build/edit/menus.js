"use strict";

// The right-click menus (canvas 2026-10-25, B + D + E): on the frame, on a filmstrip tile and on an
// anchor mark. Each is a list of what edit can already do, reached where the pointer is; nothing
// here is an action of its own. A builder takes what the menu is about and `acts` (index.js's
// actions) and returns `{ label, head, items }`, ContextMenu's props; an item carries its `run`.
// "divider" separates the groups.

import { html } from "../../../lib/html.js";
import * as marks from "./anchors.js";
import { keyOf } from "../../../lib/keymap.js";
import { t, tn } from "../../../lib/i18n.js";
import { SPECS } from "./model/transform.js";

const tidy = (items) => {
  const out = [];
  for (const item of items.filter(Boolean)) {
    if (item === "divider" && (!out.length || out[out.length - 1] === "divider")) continue;
    out.push(item);
  }
  while (out[out.length - 1] === "divider") out.pop();
  return out;
};

const dot = (hex) => html`<span class="ctx-dot" style=${{ background: hex }}></span>`;

// On the frame: the pixel under the press first (its colour, and what to do with it), then the
// selection's actions when there is one (else ways to make one), then history and the view.
// `px` is colourAt's answer for the press, or null off the frame.
export function canvasMenu({ px, selected, keyed, colour, canUndo, canRedo, grid, hasFrame }, acts) {
  const solid = px && px.alpha > 0;
  const head = px && html`${solid && html`<span class="ctx-swatch" style=${{ background: px.hex }}></span>`}
    <span class="ctx-hex">${solid ? px.hex : "see-through"}</span><span>x ${px.x} · y ${px.y}</span>`;
  return {
    label: "frame menu",
    head,
    items: tidy([
      solid && { id: "use", label: "use as the colour", icon: dot(px.hex), run: () => acts.useColour(px.hex) },
      solid && keyed && { id: "key", label: "key this colour out", desc: "remove background", run: () => acts.keyOut(px.hex) },
      solid && { id: "region", label: "select this region", key: keyOf("edit.tools", "tool.wand"), run: () => acts.selectColour(px, true) },
      solid && { id: "everywhere", label: "select this colour everywhere", run: () => acts.selectColour(px, false) },
      "divider",
      ...(selected
        ? [
          { id: "erase", label: "erase the selection", key: keyOf("edit", "erase"), run: () => acts.onSelection("erase") },
          { id: "fill", label: "fill", icon: dot(colour), run: () => acts.onSelection("fill") },
          { id: "recolour", label: "recolour", icon: dot(colour), run: () => acts.onSelection("recolour") },
          { id: "darker", label: "darker", run: () => acts.onSelection("darker") },
          { id: "lighter", label: "lighter", run: () => acts.onSelection("lighter") },
          "divider",
          { id: "invert", label: "invert", key: keyOf("edit", "invert"), run: acts.invert },
          { id: "deselect", label: "deselect", key: keyOf("edit", "deselect"), run: acts.deselect },
        ]
        : hasFrame
        ? [
          { id: "sprite", label: "select the whole sprite", run: acts.selectSprite },
          { id: "edge", label: "select its edge", desc: "band 1 px", run: acts.selectEdge },
        ]
        : []),
      "divider",
      hasFrame && transformItems(acts),
      "divider",
      { id: "undo", label: "undo", key: keyOf("edit", "undo"), disabled: !canUndo, run: acts.undo },
      { id: "redo", label: "redo", key: keyOf("edit", "redo"), disabled: !canRedo, run: acts.redo },
      "divider",
      { id: "real", label: "real size", key: keyOf("edit", "actualSize"), disabled: !hasFrame, run: acts.actualSize },
      { id: "fit", label: "fit", key: keyOf("edit", "fit"), disabled: !hasFrame, run: acts.fit },
      { id: "grid", label: "pixel grid", key: keyOf("edit", "pixelGrid"), on: grid, run: acts.toggleGrid },
    ]),
  };
}

// "transform ›" (canvas 2026-10-30, 11B): the transform tool's operations on this frame and the
// checked (or the selection, when there is one), as their keys do them, then the two that ask.
function transformItems(acts) {
  return {
    id: "transform",
    label: t("transform"),
    items: [
      { id: "flip-x", label: t("flip across"), key: keyOf("edit", "flipAcross"), run: () => acts.transform(SPECS.flipX) },
      { id: "flip-y", label: t("flip down"), key: keyOf("edit", "flipDown"), run: () => acts.transform(SPECS.flipY) },
      { id: "turn-left", label: t("turn left 90°"), key: keyOf("edit", "turnLeft"), run: () => acts.transform(SPECS.left) },
      { id: "turn-right", label: t("turn right 90°"), key: keyOf("edit", "turnRight"), run: () => acts.transform(SPECS.right) },
      { id: "turn-half", label: t("turn 180°"), run: () => acts.transform(SPECS.half) },
      "divider",
      { id: "turn-by", label: t("turn by…"), run: () => acts.turnBy(null) },
      { id: "every", label: t("on every frame…"), run: () => acts.turnEvery() },
    ],
  };
}

// On a filmstrip tile: the batch checks, then that frame's own actions.
// `checkedCount` frames checked: the flip and the turn land on them, else on this tile's frame.
export function tileMenu({ index, count, checked, carries, hasPrevious, touched, busy, checkedCount = 0 }, acts) {
  return {
    label: `frame ${index + 1} menu`,
    head: html`<span>frame ${index + 1} of ${count}</span>`,
    items: tidy([
      { id: "check", label: checked ? "uncheck this frame" : "check this frame", run: () => acts.toggleChecked(index) },
      index < count - 1 && { id: "to-end", label: `check ${index + 1} → ${count}`, desc: "to the end", run: () => acts.checkFrom(index) },
      { id: "all", label: "check every frame", key: keyOf("edit", "checkAll"), run: acts.checkAll },
      "divider",
      index > 0 && {
        id: "anchors", label: `copy anchors from frame ${index}`, disabled: !hasPrevious, run: () => acts.copyAnchors(index - 1, index),
      },
      carries && { id: "no-anchors", label: "take this frame's anchors off", run: () => acts.clearAnchors(index) },
      { id: "bg", label: "remove background on this frame", disabled: busy, run: () => acts.removeOn(index) },
      { id: "reset", label: "reset its hand work", disabled: !touched, run: () => acts.resetOn(index) },
      "divider",
      checkedCount > 0
        ? { id: "flip-checked", label: tn(checkedCount, "flip the {n} checked frame", "flip the {n} checked frames"), disabled: busy, run: () => acts.flipChecked() }
        : { id: "flip-tile", label: t("flip this frame"), disabled: busy, run: () => acts.flipOn(index) },
      checkedCount > 0
        ? { id: "turn-checked", label: tn(checkedCount, "turn the {n} checked frame…", "turn the {n} checked frames…"), disabled: busy, run: () => acts.turnBy(null, true) }
        : { id: "turn-tile", label: t("turn this frame…"), disabled: busy, run: () => acts.turnBy([index]) },
      "divider",
      { id: "png", label: "copy as PNG", run: () => acts.copyPng(index) },
    ]),
  };
}

// What a press at `p` (frame pixels) is on, among this frame's marks: a point or the pivot within a
// few screen pixels, else the box it is inside (the hitbox first, as it is drawn over the hurtbox).
export function markAt(entry, p, zoom) {
  const near = (q) => Math.hypot(q[0] - p.x, q[1] - p.y) * zoom <= 8;
  for (const [name, at] of Object.entries(entry.points || {})) if (near(at)) return { kind: "point", name, value: at };
  if (entry.pivot && near(entry.pivot)) return { kind: "pivot", name: "", value: entry.pivot };
  for (const kind of ["hitbox", "hurtbox"]) {
    const value = entry[kind];
    if (!value) continue;
    const [x, y, w, h] = marks.boundsOf(value);
    if (p.x >= x && p.x <= x + w && p.y >= y && p.y <= y + h) return { kind, name: "", value };
  }
  return null;
}

const BOX_SHAPES = ["rect", "ellipse", "capsule"];

// On an anchor mark: copy it to other frames, change a box's shape, take it off.
export function markMenu({ mark, index, count, checkedOthers, foot }, acts) {
  const { kind, name, value } = mark;
  const shape = kind === "hurtbox" || kind === "hitbox" ? marks.shapeOf(value) : null;
  const b = shape && marks.boundsOf(value);
  const title = kind === "point" ? `${name} · ${value[0]}, ${value[1]}`
    : kind === "pivot" ? `pivot · ${value[0]}, ${value[1]}`
    : `${kind} · ${shape} ${b[2]}×${b[3]}`;
  return {
    label: `${kind} menu`,
    head: html`<span class="ctx-hex">${title}</span>`,
    items: tidy([
      { id: "next", label: "copy to the next frame", disabled: index >= count - 1, run: () => acts.copyMark(mark, [index + 1]) },
      {
        id: "checked", label: "copy to the checked", desc: `${checkedOthers.length} checked`, disabled: !checkedOthers.length,
        run: () => acts.copyMark(mark, checkedOthers),
      },
      { id: "every", label: "copy to every frame", run: () => acts.copyMark(mark, null) },
      kind === "pivot" && foot != null && {
        id: "foot", label: "snap to the foot line", desc: `y ${foot}`, disabled: value[1] === foot,
        run: () => acts.setMark(mark, [value[0], foot]),
      },
      "divider",
      ...(BOX_SHAPES.includes(shape)
        ? BOX_SHAPES.filter((s) => s !== shape).map((s) => ({
          id: "as-" + s, label: `make it ${s === "ellipse" ? "an" : "a"} ${s}`, run: () => acts.setMark(mark, marks.withShape(s, b)),
        }))
        : []),
      shape === "polygon" && !marks.isConvex(value.points) && { id: "convex", label: "make convex", run: () => acts.convex(kind) },
      "divider",
      { id: "delete", label: "delete", key: keyOf("edit.tools", "anchorDelete"), danger: true, run: () => acts.deleteMark(mark) },
    ]),
  };
}

// On a row of the layers strip (canvas 2026-10-25, D): make, rename and lay out layers, then clear or
// delete one. `slot` is the layout's entry; `checked` how many other frames are checked.
export function layerMenu({ slot, solo, canMerge, canRemove, checked, busy }, acts) {
  return {
    label: `${slot.name} menu`,
    head: html`<span>${slot.name}</span><span>${slot.kind === "mask" ? "mask" : "pixels"}</span>`,
    items: tidy([
      { id: "new", label: "new paint layer above", key: keyOf("edit", "newLayer"), run: () => acts.add("pixels") },
      { id: "new-mask", label: "new mask above", run: () => acts.add("mask") },
      { id: "duplicate", label: "duplicate", key: keyOf("edit", "duplicateLayer"), disabled: busy, run: () => acts.duplicate(slot.id) },
      { id: "rename", label: "rename…", key: keyOf("edit", "renameLayer"), run: () => acts.rename(slot.id) },
      "divider",
      { id: "merge", label: "merge down", key: keyOf("edit", "mergeDown"), disabled: !canMerge || busy, run: () => acts.mergeDown(slot.id) },
      { id: "solo", label: solo ? "show all layers" : "show only this", desc: "alt+click the eye", run: () => acts.solo(slot.id) },
      { id: "visible", label: slot.visible ? "hide" : "show", key: keyOf("edit", "toggleLayer"), run: () => acts.toggle(slot.id) },
      "divider",
      { id: "clear", label: "clear on this frame", run: () => acts.clearHere(slot.id) },
      checked > 0 && { id: "clear-checked", label: `clear on the ${checked} checked frames`, run: () => acts.clearChecked(slot.id) },
      { id: "delete", label: "delete layer", danger: true, disabled: !canRemove, run: () => acts.remove(slot.id) },
    ]),
  };
}
