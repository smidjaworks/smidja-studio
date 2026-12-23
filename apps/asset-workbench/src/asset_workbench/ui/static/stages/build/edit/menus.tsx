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
import { tidyMenu } from "../../../ui/menus.js";
import type { MenuAction } from "../../../ui/menus.js";
import type { PixelColour } from "./tools/index.js";
import type { SelectionAct } from "./selecting.js";

// A row of an edit menu: an action that runs, a submenu of them, or a divider.
export type RunItem = MenuAction & { run?: () => void; items?: ReadonlyArray<MenuRow> };
export type MenuRow = RunItem | "divider";
// What a builder answers: ContextMenu's label, head and items.
export type EditMenu = { label: string; head: ComponentChildren; items: MenuRow[] };

// A row, or a falsy hole a condition left, dropped by `tidyMenu` (ui/menus.tsx).
export type Maybe = MenuRow | false | null | undefined | "" | 0;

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
  canvasSize: () => void;
};

type CanvasMenuAbout = {
  px: PixelColour | null; selected: boolean; selectedElsewhere: boolean; keyed: boolean; colour: string;
  canUndo: boolean; canRedo: boolean; grid: boolean; hasFrame: boolean;
};

function CanvasHead({ px }: { px: PixelColour }): JSX.Element {
  const isSolid = px.alpha > 0;
  return (
    <>
      {isSolid && <span class="ctx-swatch" style={{ background: px.hex }}></span>}
      <span class="ctx-hex">{isSolid ? px.hex : t("see-through")}</span><span>x {px.x} · y {px.y}</span>
    </>
  );
}

// The pixel under the press: its colour, and what to do with it.
function pixelItems(px: PixelColour | null, keyed: boolean, acts: CanvasActs): Maybe[] {
  if (!px || !(px.alpha > 0)) return [];
  return [
    { id: "use", label: t("use as the colour"), icon: dot(px.hex), run: () => acts.useColour(px.hex) },
    keyed && { id: "key", label: t("key this colour out"), desc: t("remove background"), run: () => acts.keyOut(px.hex) },
    { id: "region", label: t("select this region"), key: keyOf("edit.tools", "tool.wand"), run: () => acts.selectColour(px, true) },
    { id: "everywhere", label: t("select this colour everywhere"), run: () => acts.selectColour(px, false) },
  ];
}

// The selection's actions when there is one, else ways to make one.
function selectionItems(selected: boolean, selectedElsewhere: boolean, hasFrame: boolean, colour: string, acts: CanvasActs): MenuRow[] {
  if (selected) {
    return [
      { id: "deselect", label: t("deselect"), key: keyOf("edit", "deselect"), run: acts.deselect },
      { id: "invert", label: t("invert"), key: keyOf("edit", "invert"), run: acts.invert },
      "divider",
      { id: "erase", label: t("erase the selection"), key: keyOf("edit", "erase"), run: () => acts.onSelection("erase") },
      { id: "fill", label: t("fill"), icon: dot(colour), run: () => acts.onSelection("fill") },
      { id: "recolour", label: t("recolour"), icon: dot(colour), run: () => acts.onSelection("recolour") },
      { id: "darker", label: t("darker"), run: () => acts.onSelection("darker") },
      { id: "lighter", label: t("lighter"), run: () => acts.onSelection("lighter") },
    ];
  }
  if (!hasFrame) return [];
  return [
    // Only other frames of the batch have pixels selected.
    ...(selectedElsewhere ? [{ id: "deselect", label: t("deselect"), desc: t("on the other frames"), run: acts.deselect }] : []),
    { id: "sprite", label: t("select the whole sprite"), run: acts.selectSprite },
    { id: "edge", label: t("select its edge"), desc: t("band 1 px"), run: acts.selectEdge },
  ];
}

// On the frame: the pixel under the press first (its colour, and what to do with it), then the
// selection's actions when there is one (else ways to make one), then history and the view.
// `px` is colourAt's answer for the press, or null off the frame.
export function canvasMenu({ px, selected, selectedElsewhere, keyed, colour, canUndo, canRedo, grid, hasFrame }: CanvasMenuAbout, acts: CanvasActs): EditMenu {
  return {
    label: t("frame menu"),
    head: px && <CanvasHead px={px} />,
    items: tidyMenu<RunItem>([
      ...pixelItems(px, keyed, acts),
      "divider",
      ...selectionItems(selected, selectedElsewhere, hasFrame, colour, acts),
      "divider",
      hasFrame && transformItems(acts),
      hasFrame && { id: "canvas", label: t("canvas size"), key: keyOf("edit.tools", "tool.canvas"), run: acts.canvasSize },
      "divider",
      { id: "undo", label: t("undo"), key: keyOf("edit", "undo"), disabled: !canUndo, run: acts.undo },
      { id: "redo", label: t("redo"), key: keyOf("edit", "redo"), disabled: !canRedo, run: acts.redo },
      "divider",
      { id: "real", label: t("real size"), key: keyOf("edit", "actualSize"), disabled: !hasFrame, run: acts.actualSize },
      { id: "fit", label: t("fit"), key: keyOf("edit", "fit"), disabled: !hasFrame, run: acts.fit },
      { id: "grid", label: t("pixel grid"), key: keyOf("edit", "pixelGrid"), on: grid, run: acts.toggleGrid },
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
  uncheckAll: () => void;
  copyAnchors: (from: number, to: number) => void;
  clearAnchors: (index: number) => void;
  removeOn: (index: number) => void;
  resetOn: (indices: number[]) => void;
  flipChecked: () => void;
  flipOn: (index: number) => void;
  turnBy: (indices: number[] | null, checkedOnes?: boolean) => void;
  // "crop…" on the set, from this frame; null where the host keeps no versions.
  cropFrom: ((index: number) => void) | null;
  copyPng: (index: number) => void;
  askRemove: (indices: number[]) => void;
};

// `saves` is the version a removal would save (remove_frames.ts), null where the host keeps no
// versions: then a frame is not removed here.
type TileMenuAbout = {
  index: number; count: number; checked: boolean; carries: boolean; hasPrevious: boolean;
  touched: boolean; busy: boolean; checkedCount?: number; checkedFrames?: number[]; workedChecked?: number[]; saves?: number | null;
};

// "remove this frame…" and, with two or more checked, "remove the N checked frames…": the ask is
// remove_frames_dialog.tsx. A set keeps at least one frame.
function tileRemoveItems({ index, count, busy, checkedFrames = [], saves = null }: TileMenuAbout, acts: TileActs): Maybe[] {
  if (saves === null) return [];
  const isLast = count <= 1;
  return [
    "divider",
    { id: "remove-frame", label: t("remove this frame…"), key: keyOf("edit.filmstrip", "removeFrames"), danger: true,
      disabled: busy || isLast, desc: isLast ? t("a set keeps at least one frame") : undefined, run: () => acts.askRemove([index]) },
    checkedFrames.length >= 2 && {
      id: "remove-checked", label: tn(checkedFrames.length, "remove the {n} checked frame…", "remove the {n} checked frames…"), danger: true,
      disabled: busy || checkedFrames.length >= count, desc: t("saves v{n} without them", { n: saves }), run: () => acts.askRemove(checkedFrames),
    },
  ];
}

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

// On a filmstrip tile: the batch checks (*uncheck every frame* while any are), then that frame's own actions.
// `checkedCount` frames checked: the flip and the turn land on them, else on this tile's frame.
export function tileMenu(about: TileMenuAbout, acts: TileActs): EditMenu {
  const { index, count, checked, carries, hasPrevious, touched, busy, checkedCount = 0, workedChecked = [] } = about;
  return {
    label: t("frame {n} menu", { n: index + 1 }),
    head: <span>{t("frame {n} of {count}", { n: index + 1, count })}</span>,
    items: tidyMenu<RunItem>([
      { id: "check", label: checked ? t("uncheck this frame") : t("check this frame"), run: () => acts.toggleChecked(index) },
      index < count - 1 && { id: "to-end", label: t("check {from} → {to}", { from: index + 1, to: count }), desc: t("to the end"), run: () => acts.checkFrom(index) },
      { id: "all", label: t("check every frame"), key: keyOf("edit", "checkAll"), run: acts.checkAll },
      checkedCount > 0 && { id: "none", label: t("uncheck every frame"), run: acts.uncheckAll },
      "divider",
      index > 0 && {
        id: "anchors", label: t("copy anchors from frame {n}", { n: index }), disabled: !hasPrevious, run: () => acts.copyAnchors(index - 1, index),
      },
      carries && { id: "no-anchors", label: t("take this frame's anchors off"), run: () => acts.clearAnchors(index) },
      { id: "bg", label: t("remove background on this frame"), disabled: busy, run: () => acts.removeOn(index) },
      { id: "reset", label: t("undo its hand work"), disabled: !touched, run: () => acts.resetOn([index]) },
      workedChecked.length > 0 && { id: "reset-checked", label: t("undo the checked frames' hand work"), desc: tn(workedChecked.length, "{n} frame", "{n} frames"),
        run: () => acts.resetOn(workedChecked) },
      "divider",
      ...tileTransformItems(index, busy, checkedCount, acts),
      acts.cropFrom && { id: "crop", label: t("crop…"), desc: t("one box, found around the character"), disabled: busy, run: () => acts.cropFrom!(index) },
      "divider",
      { id: "png", label: t("copy as PNG"), run: () => acts.copyPng(index) },
      ...tileRemoveItems(about, acts),
    ]),
  };
}
