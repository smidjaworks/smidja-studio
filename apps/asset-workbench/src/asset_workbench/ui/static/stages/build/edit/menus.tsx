// The right-click menus (canvas 2026-10-25, B + D + E): on the frame, on a filmstrip tile and on an
// anchor mark (mark_menu.tsx). Each is a list of what edit can already do, reached where the pointer is; nothing
// here is an action of its own. A builder takes what the menu is about and `acts` (index.tsx's
// actions) and returns `{ label, head, items }`, ContextMenu's props; an item carries its `run`.
// "divider" separates the groups. A mark's menu is mark_menu.tsx, the layers strip's layer_menu.tsx.

import type { ComponentChildren, JSX } from "preact";
import { keyOf } from "../../../lib/keymap.js";
import { t, tn } from "../../../lib/i18n.js";
import { SPECS } from "./model/transform.js";
import type { Spec } from "./model/transform.js";
import type { MenuAction } from "../../../ui/menus.js";
import type { PixelColour } from "./tools/index.js";
import type { SelectionAct } from "./selecting.js";

// A row of an edit menu: an action that runs, a submenu of them, or a divider.
export type RunItem = MenuAction & { run?: () => void; items?: ReadonlyArray<MenuRow> };
export type MenuRow = RunItem | "divider";
// What a builder answers: ContextMenu's label, head and items.
export type EditMenu = { label: string; head: ComponentChildren; items: MenuRow[] };

// A row, or a falsy hole a condition left, dropped by `tidy`.
export type Maybe = MenuRow | false | null | undefined | "" | 0;

// The rows kept, no divider first, last or twice in a row.
export function tidy(items: Maybe[]): MenuRow[] {
  const out: MenuRow[] = [];
  for (const item of items) {
    if (!item) continue;
    if (item === "divider" && (!out.length || out[out.length - 1] === "divider")) continue;
    out.push(item);
  }
  while (out[out.length - 1] === "divider") out.pop();
  return out;
}

const dot = (hex: string): JSX.Element => <span class="ctx-dot" style={{ background: hex }}></span>;

export type CanvasActs = {
  useColour: (colour: string) => void;
  keyOut: (colour: string) => void;
  selectColour: (px: PixelColour, contiguous: boolean) => void;
  selectSprite: () => void;
  selectEdge: () => void;
  onSelection: (kind: SelectionAct) => void;
  invert: () => void;
  deselect: () => void;
  undo: () => void;
  redo: () => void;
  actualSize: () => void;
  fit: () => void;
  toggleGrid: () => void;
  transform: (spec: Spec) => void;
  turnBy: (indices: number[] | null, checkedOnes?: boolean) => void;
  turnEvery: () => void;
};

type CanvasMenuAbout = {
  px: PixelColour | null; selected: boolean; keyed: boolean; colour: string;
  canUndo: boolean; canRedo: boolean; grid: boolean; hasFrame: boolean;
};

function CanvasHead({ px }: { px: PixelColour }): JSX.Element {
  const isSolid = px.alpha > 0;
  return (
    <>
      {isSolid && <span class="ctx-swatch" style={{ background: px.hex }}></span>}
      <span class="ctx-hex">{isSolid ? px.hex : "see-through"}</span><span>x {px.x} · y {px.y}</span>
    </>
  );
}

// The pixel under the press: its colour, and what to do with it.
function pixelItems(px: PixelColour | null, keyed: boolean, acts: CanvasActs): Maybe[] {
  if (!px || !(px.alpha > 0)) return [];
  return [
    { id: "use", label: "use as the colour", icon: dot(px.hex), run: () => acts.useColour(px.hex) },
    keyed && { id: "key", label: "key this colour out", desc: "remove background", run: () => acts.keyOut(px.hex) },
    { id: "region", label: "select this region", key: keyOf("edit.tools", "tool.wand"), run: () => acts.selectColour(px, true) },
    { id: "everywhere", label: "select this colour everywhere", run: () => acts.selectColour(px, false) },
  ];
}

// The selection's actions when there is one, else ways to make one.
function selectionItems(selected: boolean, hasFrame: boolean, colour: string, acts: CanvasActs): MenuRow[] {
  if (selected) {
    return [
      { id: "erase", label: "erase the selection", key: keyOf("edit", "erase"), run: () => acts.onSelection("erase") },
      { id: "fill", label: "fill", icon: dot(colour), run: () => acts.onSelection("fill") },
      { id: "recolour", label: "recolour", icon: dot(colour), run: () => acts.onSelection("recolour") },
      { id: "darker", label: "darker", run: () => acts.onSelection("darker") },
      { id: "lighter", label: "lighter", run: () => acts.onSelection("lighter") },
      "divider",
      { id: "invert", label: "invert", key: keyOf("edit", "invert"), run: acts.invert },
      { id: "deselect", label: "deselect", key: keyOf("edit", "deselect"), run: acts.deselect },
    ];
  }
  if (!hasFrame) return [];
  return [
    { id: "sprite", label: "select the whole sprite", run: acts.selectSprite },
    { id: "edge", label: "select its edge", desc: "band 1 px", run: acts.selectEdge },
  ];
}

// On the frame: the pixel under the press first (its colour, and what to do with it), then the
// selection's actions when there is one (else ways to make one), then history and the view.
// `px` is colourAt's answer for the press, or null off the frame.
export function canvasMenu({ px, selected, keyed, colour, canUndo, canRedo, grid, hasFrame }: CanvasMenuAbout, acts: CanvasActs): EditMenu {
  return {
    label: "frame menu",
    head: px && <CanvasHead px={px} />,
    items: tidy([
      ...pixelItems(px, keyed, acts),
      "divider",
      ...selectionItems(selected, hasFrame, colour, acts),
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
function transformItems(acts: CanvasActs): RunItem {
  const items: MenuRow[] = [
    { id: "flip-x", label: t("flip across"), key: keyOf("edit", "flipAcross"), run: () => acts.transform(SPECS.flipX) },
    { id: "flip-y", label: t("flip down"), key: keyOf("edit", "flipDown"), run: () => acts.transform(SPECS.flipY) },
    { id: "turn-left", label: t("turn left 90°"), key: keyOf("edit", "turnLeft"), run: () => acts.transform(SPECS.left) },
    { id: "turn-right", label: t("turn right 90°"), key: keyOf("edit", "turnRight"), run: () => acts.transform(SPECS.right) },
    { id: "turn-half", label: t("turn 180°"), run: () => acts.transform(SPECS.half) },
    "divider",
    { id: "turn-by", label: t("turn by…"), run: () => acts.turnBy(null) },
    { id: "every", label: t("on every frame…"), run: () => acts.turnEvery() },
  ];
  return { id: "transform", label: t("transform"), items };
}

export type TileActs = {
  toggleChecked: (index: number) => void;
  checkFrom: (index: number) => void;
  checkAll: () => void;
  copyAnchors: (from: number, to: number) => void;
  clearAnchors: (index: number) => void;
  removeOn: (index: number) => void;
  resetOn: (index: number) => void;
  flipChecked: () => void;
  flipOn: (index: number) => void;
  turnBy: (indices: number[] | null, checkedOnes?: boolean) => void;
  copyPng: (index: number) => void;
};

type TileMenuAbout = {
  index: number; count: number; checked: boolean; carries: boolean; hasPrevious: boolean;
  touched: boolean; busy: boolean; checkedCount?: number;
};

// The flip and the turn of a tile's menu: on the checked frames when some are, else on this one.
function tileTransformItems(index: number, busy: boolean, checkedCount: number, acts: TileActs): MenuRow[] {
  return [
    checkedCount > 0
      ? { id: "flip-checked", label: tn(checkedCount, "flip the {n} checked frame", "flip the {n} checked frames"), disabled: busy, run: () => acts.flipChecked() }
      : { id: "flip-tile", label: t("flip this frame"), disabled: busy, run: () => acts.flipOn(index) },
    checkedCount > 0
      ? { id: "turn-checked", label: tn(checkedCount, "turn the {n} checked frame…", "turn the {n} checked frames…"), disabled: busy, run: () => acts.turnBy(null, true) }
      : { id: "turn-tile", label: t("turn this frame…"), disabled: busy, run: () => acts.turnBy([index]) },
  ];
}

// On a filmstrip tile: the batch checks, then that frame's own actions.
// `checkedCount` frames checked: the flip and the turn land on them, else on this tile's frame.
export function tileMenu({ index, count, checked, carries, hasPrevious, touched, busy, checkedCount = 0 }: TileMenuAbout, acts: TileActs): EditMenu {
  return {
    label: `frame ${index + 1} menu`,
    head: <span>frame {index + 1} of {count}</span>,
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
      ...tileTransformItems(index, busy, checkedCount, acts),
      "divider",
      { id: "png", label: "copy as PNG", run: () => acts.copyPng(index) },
    ]),
  };
}
