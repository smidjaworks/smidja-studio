// The level editor's keys (the level scope of lib/keymap.js): the paint tools by their ids, then the
// selected thing's. Each works when the level has them, in edit mode; the selected thing's only with
// one selected. False leaves the key alone.

import { defineKeys, useKeymap } from "../../lib/keymap.js";
import type { ActionHandler } from "../../lib/keymap.js";
import { isThing, itemsOf } from "./model.js";
import type { Item, Level, Point, Selection, Sprite, ThingKind } from "./model.js";
import type { TileTool } from "./tiles_paint.js";
import type { LevelEdits } from "./editor_acts.js";
import { t } from "../../lib/i18n.js";

defineKeys("level", {
  undo: { keys: ["ctrl+z"], label: t("undo") },
  redo: { keys: ["ctrl+shift+z", "ctrl+y"], label: t("redo"), hint: false },
  brush: { keys: ["b"], label: t("brush") },
  box: { keys: ["r"], label: t("box") },
  fill: { keys: ["f"], label: t("fill") },
  erase: { keys: ["e"], label: t("erase") },
  nudge: { keys: ["arrowleft", "arrowright", "arrowup", "arrowdown"], label: t("nudge, shift a tile"), fixed: true },
  back: { keys: ["["], label: t("back") },
  forward: { keys: ["]"], label: t("forward") },
  flip: { keys: ["h"], label: t("flip"), hint: false },
  duplicate: { keys: ["ctrl+d"], label: t("duplicate") },
  remove: { keys: ["delete", "backspace"], label: t("remove") },
  deselect: { keys: ["escape"], label: t("deselect"), fixed: true },
});

export type EditorMode = "edit" | "play" | "budget";
const NUDGES: Record<string, [number, number]> = { arrowleft: [-1, 0], arrowright: [1, 0], arrowup: [0, -1], arrowdown: [0, 1] };

type Picked = { kind: ThingKind; index: number };
type ThingHandler = (item: Item & Point, picked: Picked, event: KeyboardEvent, key: string) => boolean | void;

type LevelKeysOptions = {
  level: Level | null; mode: EditorMode; setMode: (mode: EditorMode) => void; isQuiet: boolean;
  selection: Selection; setSelection: (selection: Selection) => void; paintIndex: number; setTool: (tool: TileTool) => void;
  undo: () => void; redo: () => void; edits: LevelEdits;
};

// Esc: back to edit from play, else let go of what is selected.
function deselectKey({ level, mode, setMode, isQuiet, selection, setSelection }: LevelKeysOptions): ActionHandler {
  return () => {
    if (!level || isQuiet) return false;
    if (mode === "play") { setMode("edit"); return true; }
    if (mode !== "edit" || !selection) return false;
    setSelection(null);
    return true;
  };
}

export function useLevelKeys(options: LevelKeysOptions): void {
  const { level, mode, isQuiet, selection, paintIndex, setTool, edits } = options;
  const inEdit = (handler: ActionHandler): ActionHandler => (event, key) => (isQuiet || mode !== "edit" ? false : handler(event, key));
  // A key for the selected sprite, prop or marker, given it.
  const onThing = (handler: ThingHandler): ActionHandler => inEdit((event, key) => {
    if (!level || !selection || !isThing(selection.kind) || !("index" in selection)) return false;
    const picked = { kind: selection.kind, index: selection.index };
    const item = itemsOf(level, picked.kind)[picked.index] as (Item & Point) | undefined; // a thing has a place
    return item ? handler(item, picked, event, key) : false;
  });
  // A sprite's or a prop's: a marker is not drawn in front of anything, nor flipped.
  const onPlaced = (handler: ThingHandler): ActionHandler => onThing((item, picked, event, key) => (picked.kind !== "marker" ? handler(item, picked, event, key) : false));
  const pickTool = (id: TileTool): ActionHandler => inEdit(() => (paintIndex >= 0 ? setTool(id) : false));
  useKeymap("level", {
    deselect: deselectKey(options),
    undo: inEdit((event) => { event.preventDefault(); options.undo(); }),
    redo: inEdit((event) => { event.preventDefault(); options.redo(); }),
    brush: pickTool("brush"),
    box: pickTool("box"),
    fill: pickTool("fill"),
    erase: pickTool("erase"),
    remove: onThing((item, { kind, index }) => edits.removeItem(kind, index)),
    duplicate: onThing((item, { kind, index }, event) => { event.preventDefault(); edits.duplicate(kind, index); }),
    back: onPlaced((item, { kind, index }) => edits.restack(kind, index, -1)),
    forward: onPlaced((item, { kind, index }) => edits.restack(kind, index, 1)),
    flip: onPlaced((item, { kind, index }) => edits.patchItem(kind, index, { flip: !(item as Sprite).flip })), // a placed thing flips
    nudge: onThing((item, { kind, index }, event, key) => {
      const by = NUDGES[key];
      if (!by || !level) return false;
      const step = event.shiftKey ? level.tile : 1;
      event.preventDefault();
      edits.patchItem(kind, index, { x: Math.max(0, item.x + by[0] * step), y: Math.max(0, item.y + by[1] * step) });
    }),
  }, { active: !!level });
}
