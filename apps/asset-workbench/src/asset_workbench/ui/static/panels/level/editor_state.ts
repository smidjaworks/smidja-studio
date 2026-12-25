// Everything the level editor holds (editor.tsx), gathered: the level (editor_doc.ts), what is shown
// and chosen, what it does (editor_acts.ts), play and budget mode, the menus, the keys and ctrl+K.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { useCommands } from "../../lib/commands.js";
import { useBanner } from "../../ui/banner.js";
import { useLayerChanges, useLevelDoc } from "./editor_doc.js";
import type { LevelDoc } from "./editor_doc.js";
import { middleOf, useLevelActs } from "./editor_acts.js";
import type { LevelEdits, Picking } from "./editor_acts.js";
import { useLevelKeys } from "./editor_keys.js";
import type { EditorMode } from "./editor_keys.js";
import { addItems, layerMenu, levelMenu, thingMenu, tilesMenu } from "./menus.js";
import type { LevelShelfTab, Menu } from "./menus.js";
import { openSplit } from "./split.js";
import { playable } from "./play_model.js";
import { usePlay } from "./play.js";
import type { PlaySettings } from "./play.js";
import { useBudget } from "./budget.js";
import type { CanvasMenuAsk } from "./canvas.js";
import type { ListView } from "./list.js";
import type { TileTool } from "./tiles_paint.js";
import { isThing, itemsOf } from "./model.js";
import type { ItemKind, Level, Point, Selection, Stamp, ThingKind } from "./model.js";
import { t, tw, w } from "../../lib/i18n.js";

// A menu open at a point of the page.
type OpenMenu = Menu & { at: Point };

// How the level is looked at: the zoom, the grid, snapping, animation and the edge check.
function useLook() {
  const [zoomMode, setZoomMode] = useState("fit");
  const [hasGrid, setGrid] = useState(true);
  const [isSnapped, setSnap] = useState(true);
  const [isAnimated, setAnimate] = useState(true);
  const [showSeams, setShowSeams] = useState(true);
  return { zoomMode, setZoomMode, hasGrid, setGrid, isSnapped, setSnap, isAnimated, setAnimate, showSeams, setShowSeams };
}

// What is open over the editor (a menu, the picture dialog, export) and beside the level (the shelf, on a tab).
function useOpen() {
  const [menu, setMenu] = useState<OpenMenu | null>(null);
  const [picking, setPicking] = useState<Picking | null>(null);
  const [shelf, setShelf] = useState<LevelShelfTab | null>(null);
  const [isExporting, setExporting] = useState(false);
  return { menu, setMenu, picking, setPicking, shelf, setShelf, isExporting, setExporting };
}

// The tile layer painted: the tool, the stamp, and whether a click marks a tile solid instead.
function usePainting(selection: Selection) {
  const [tool, setTool] = useState<TileTool>("brush");
  const [stamp, setStamp] = useState<Stamp | null>(null);
  const [isMarking, setMarking] = useState(false);
  const paintIndex = selection?.kind === "tiles" ? selection.index : -1;
  useEffect(() => { setStamp(null); setMarking(false); }, [paintIndex]);
  return { tool, setTool, stamp, setStamp, isMarking, setMarking, paintIndex };
}

function useEditorView() {
  const [selection, setSelection] = useState<Selection>(null);
  const [hidden, setHidden] = useState(() => new Set<string>());
  const [cameraX, setCameraX] = useState(0);
  const [view, setView] = useState<ListView>("layers");
  const [mode, setMode] = useState<EditorMode>("edit");
  const [playAs, setPlayAs] = useState("");
  const [playing, setPlaying] = useState<PlaySettings>({ run: 140, jump: 3, boxes: false, slow: false });
  return {
    selection, setSelection, hidden, setHidden, cameraX, setCameraX, view, setView, mode, setMode, playAs, setPlayAs, playing, setPlaying,
    ...useLook(), ...useOpen(), ...usePainting(selection),
  };
}

type EditorView = ReturnType<typeof useEditorView>;

// Play and budget mode: who can play, who does, the game's frame, and what the level weighs.
function usePlayMode(areaId: string, doc: LevelDoc, ui: EditorView) {
  const showBanner = useBanner();
  const owners = playable(doc.slots);
  const owner = owners.has(ui.playAs) ? ui.playAs : [...owners.keys()][0] || "";
  const ownSlots = owners.get(owner) || [];
  const budget = useBudget(areaId, ui.mode === "budget", (e) => showBanner.error(e));
  const frame = usePlay({ isOn: ui.mode === "play" && !!doc.level && ownSlots.length > 0, level: doc.level, run: ui.playing.run, jump: ui.playing.jump,
    isSlow: ui.playing.slow, onExit: () => ui.setMode("edit") });
  return { owners, owner, ownSlots, budget, frame };
}

// The right-click menus: on the level or a thing drawn on it, and on a row of the list.
function useMenus(doc: LevelDoc, ui: EditorView, edits: LevelEdits) {
  const open = (built: Menu, at: Point): void => ui.setMenu({ ...built, at });
  const thing = (kind: ThingKind, index: number): Menu => thingMenu(kind, index, itemsOf(doc.level as Level, kind)[index], edits.acts); // a menu opens once the level is read
  const canvasMenu = ({ kind, index, point, at }: CanvasMenuAsk): void => {
    if (kind === "level") open(levelMenu(point, edits.acts), at);
    else open(thing(kind, index), at);
  };
  const listMenu = (kind: ItemKind | "layer", key: number | string, e: MouseEvent): void => {
    e.preventDefault();
    const where = { x: e.clientX, y: e.clientY };
    if (kind === "layer") {
      const id = String(key);
      ui.setSelection({ kind, id });
      const layer = doc.layers.find((each) => each.id === id);
      if (layer) open(layerMenu(id, layer, edits.acts), where);
      return;
    }
    const index = Number(key);
    ui.setSelection({ kind, index });
    if (kind === "tiles") open(tilesMenu(index, (doc.level as Level).tiles[index], edits.acts), where); // the list is drawn once the level is read
    else if (isThing(kind)) open(thing(kind, index), where);
  };
  return { canvasMenu, listMenu };
}

// The palette's words for each thing to add.
const COMMAND_WORDS: Record<string, string> = {
  prop: w("add a prop…"), character: w("add a character…"), layer: w("add a background layer…"), marker: w("add a marker"), tiles: w("add a tile layer"),
};

// Ctrl+K: each thing to add, in the middle of the camera, and the split.
function useLevelCommands(doc: LevelDoc, ui: EditorView, edits: LevelEdits, onSplit: () => void): void {
  const isOn = !!doc.level && ui.mode === "edit";
  useCommands(doc.data ? t("in {name}", { name: doc.data.area.name }) : t("level"), isOn
    ? [...addItems(edits.acts, middleOf(doc.level as Level, ui.cameraX)).map((item) => ({ id: `level-add-${item.id}`, // isOn says there is a level
        label: tw(COMMAND_WORDS[item.id] ?? item.label), detail: t("in the middle of the camera"), run: item.run })),
      { id: "level-split", label: t("split a picture into layers…"), detail: t("through ComfyUI"), run: onSplit }]
    : []);
}

export function useEditor(areaId: string, version: number, onBack: () => void) {
  const doc = useLevelDoc(areaId, version, onBack);
  const layerChanges = useLayerChanges(areaId, doc);
  const ui = useEditorView();
  const edits = useLevelActs(areaId, doc, ui, layerChanges);
  const play = usePlayMode(areaId, doc, ui);
  const menus = useMenus(doc, ui, edits);
  // Split is a session dialog (split.tsx): it outlives the editor, which hears when its layers are placed.
  const split = (): void => openSplit({ id: areaId, name: doc.data?.area.name || "" }, doc.layers, { onPlaced: doc.reread });
  useLevelCommands(doc, ui, edits, split);
  useLevelKeys({
    level: doc.level, mode: ui.mode, setMode: ui.setMode, isQuiet: !doc.level || !!ui.picking || !!ui.menu,
    selection: ui.selection, setSelection: ui.setSelection, paintIndex: ui.paintIndex, setTool: ui.setTool, undo: doc.undo, redo: doc.redo, edits,
  });
  const viewRef = useRef<HTMLDivElement | null>(null);
  return { doc, layerChanges, ui, edits, play, menus, viewRef, split };
}

export type EditorState = ReturnType<typeof useEditor>;
