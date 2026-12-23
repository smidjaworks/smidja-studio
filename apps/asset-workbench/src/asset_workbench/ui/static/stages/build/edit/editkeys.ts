// The editor's keys: the tool in hand first (its onKey), then the editor's own (the `edit` scope
// of the keymap, keymap.ts: undo, the selection, the layers, zoom, frames, the flips and quarter
// turns, which transforming.ts runs whatever tool is in hand) and the tools' shortcuts (the
// `edit.tools` scope, one action per tool, its default the tool's `key`). A few of the editor's go
// before the tool: undo and redo, Escape for the sampler or compare, the held space, alt and the
// layer stepping. The tool's own keys ([ ] for the pencil's sizes, the arrows nudging a selection or
// a mark, the anchors' Enter, Backspace, Delete and ctrl+D, the transform's Enter and Escape) stay
// the tool's, listed in the tools scope as fixed. useKeys binds the handler once; what it reads is
// fresh through `live`.

import type { RefObject } from "preact";
import { TOOLS, toolById } from "./tools/index.js";
import type { ToolCtx } from "./tools/index.js";
import { clamp } from "../../../lib/format.js";
import { useKeys } from "../../../lib/keys.js";
import "../stage_keys.js";
import { actionOf, chordOf, handle } from "../../../lib/keymap.js";
import type { ActionHandler } from "../../../lib/keymap.js";
import { knob } from "../../../lib/knobs.js";
import { SPECS } from "./model/transform.js";
import type { Sampler } from "../../../ui/color_box.js";
import type { EditStore } from "./store.js";
import type { SettingsPatch } from "./settings.js";
import type { Layering } from "./layering.js";
import { hasSelectionHere } from "./selecting.js";
import type { SelectionAct } from "./selecting.js";
import type { Transforming } from "./transforming.js";
import type { Live } from "./live.js";
import type { Point, Size } from "./model/types.js";

// The editor's actions heard before the tool in hand.
const FIRST = new Set(["undo", "redo", "checkAll", "cancel", "pan", "layerBelow", "layerAbove"]);

// What the keys still do with AI: move about the set and the frame, and look at it as it was.
const AI_KEYS = new Set(["pan", "zoomIn", "zoomOut", "fit", "actualSize", "pixelGrid", "prevFrame", "nextFrame", "playFrames", "checkAll", "showOriginal"]);

export type KeysEnv = {
  actualSize: (frame: Size | null | undefined) => void;
  askRemove: () => void;
  checkAll: () => void;
  ctxRef: RefObject<ToolCtx | null>;
  dropSelection: () => void;
  fit: (frame: Size | null | undefined) => void;
  invertSelection: () => void;
  layering: Layering;
  live: Live;
  onSelection: (kind: SelectionAct) => void;
  redo: () => void;
  renameActive: () => void;
  sample: (sampler: Sampler | null) => void;
  sampler: RefObject<Sampler | null>;
  setAltHeld: StateSetter<boolean>;
  setBgPreview: StateSetter<boolean>;
  togglePlay: () => void;
  setBefore: (isBefore: boolean) => void;
  setComparing: StateSetter<boolean>;
  setSettings: (patch: SettingsPatch) => void;
  setSpaceHeld: StateSetter<boolean>;
  stepFrame: (dir: number) => void;
  store: EditStore;
  transforming: Transforming;
  undo: () => void;
  zoomBy: (factor: number, centre?: Point | null) => void;
};

export type EditKeys = { selectionHere: () => boolean; tookKey: (event: KeyboardEvent, key: string) => boolean };

const taking = (fn: () => void): ActionHandler => (event) => { event.preventDefault(); fn(); };

// Whether the key is pressed with the focus on the filmstrip (a tile clicked, or tabbed to).
const onFilmstrip = (event: KeyboardEvent): boolean => event.target instanceof Element && !!event.target.closest(".filmstrip");

// The pencil's and the brushes' size a step bigger (sign 1) or smaller (-1).
function sizeBy(env: KeysEnv, sign: number): void {
  const set = env.live.current.settings;
  const by = Math.max(1, Math.round((set.size * knob("edit", "brush_step", 10)) / 100));
  env.setSettings({ size: clamp(set.size + sign * by, 1, 200) });
}

// Escape: the sampler, compare, the tool's draft, the selection, in that order.
function cancelling(env: KeysEnv, keys: EditKeys): ActionHandler {
  return (event, key) => {
    if (env.sampler.current) { env.sampler.current.cancel(); env.sample(null); }
    else if (env.live.current.comparing) env.setComparing(false);
    else if (keys.tookKey(event, key)) { /* the tool's: a draft dropped */ }
    else if (keys.selectionHere()) { event.preventDefault(); env.dropSelection(); }
    else return false;
    return true;
  };
}

// An action that only means something with a selection on this frame; the key goes on without one.
function onSelected(keys: EditKeys, fn: () => void): ActionHandler {
  return (event) => { if (!keys.selectionHere()) return false; event.preventDefault(); fn(); return true; };
}

function layerHandlers(env: KeysEnv): Record<string, ActionHandler> {
  const { layering, store } = env;
  const active = () => store.layout.active!; // the layout always has an active layer
  return {
    layerBelow: taking(() => layering.stepActive(-1)),
    layerAbove: taking(() => layering.stepActive(1)),
    newLayer: () => layering.add("pixels"),
    duplicateLayer: taking(() => layering.duplicate(active())),
    mergeDown: taking(() => layering.mergeDown(active())),
    toggleLayer: taking(() => layering.toggle(active())),
    renameLayer: taking(env.renameActive),
  };
}

function viewHandlers(env: KeysEnv): Record<string, ActionHandler> {
  const { live, store, transforming } = env;
  const zoomStep = () => knob("edit", "zoom_step", 1.5);
  const shown = () => store.frames.get(live.current.active);
  return {
    brushSmaller: () => sizeBy(env, -1),
    brushBigger: () => sizeBy(env, 1),
    zoomIn: () => env.zoomBy(zoomStep()),
    zoomOut: () => env.zoomBy(1 / zoomStep()),
    fit: () => env.fit(shown()),
    actualSize: () => env.actualSize(shown()),
    pixelGrid: () => env.setSettings({ pixelGrid: !live.current.settings.pixelGrid }),
    // Held: the frame without recolour's preview (colours.ts); any key let go ends it.
    showOriginal: () => env.setBefore(true),
    bgPreview: taking(() => env.setBgPreview((on) => !on)),
    playFrames: taking(() => env.togglePlay()),
    flipAcross: taking(() => transforming.byKey(SPECS.flipX)),
    flipDown: taking(() => transforming.byKey(SPECS.flipY)),
    turnLeft: taking(() => transforming.byKey(SPECS.left)),
    turnRight: taking(() => transforming.byKey(SPECS.right)),
    prevFrame: () => env.stepFrame(-1),
    nextFrame: () => env.stepFrame(1),
  };
}

function editHandlers(env: KeysEnv, keys: EditKeys): Record<string, ActionHandler> {
  return {
    undo: taking(env.undo),
    redo: taking(env.redo),
    checkAll: taking(env.checkAll),
    cancel: cancelling(env, keys),
    pan: taking(() => env.setSpaceHeld(true)),
    erase: onSelected(keys, () => env.onSelection("erase")),
    deselect: onSelected(keys, env.dropSelection),
    invert: taking(env.invertSelection),
    ...layerHandlers(env),
    ...viewHandlers(env),
  };
}

export function useEditKeys(env: KeysEnv): EditKeys {
  const { ctxRef, live, store } = env;
  const keys: EditKeys = {
    selectionHere: () => hasSelectionHere(store, live),
    tookKey: (event, key) => {
      const own = toolById(live.current.settings.tool).onKey;
      return !!own && own(ctxRef.current!, event, key); // set on every render, before any key
    },
  };
  const own = handle("edit", editHandlers(env, keys));
  const tools = handle("edit.tools", Object.fromEntries(TOOLS.map((tool) => [`tool.${tool.id}`, () => env.setSettings({ tool: tool.id })])));
  const strip = handle("edit.filmstrip", { removeFrames: taking(env.askRemove) });

  // The page's keys are one layer (keys.ts): a dialog over the page, or the viewer, takes them
  // first; a key typed into a field is the field's. The filmstrip's go first while it has the focus
  // (Del there removes a frame; on the canvas it erases the selection).
  useKeys((event, key) => {
    if (live.current.isAi) return AI_KEYS.has(actionOf("edit", chordOf(event)) ?? "") && own(event, key);
    if (key === "alt") { event.preventDefault(); env.setAltHeld(true); return true; }
    if (onFilmstrip(event) && strip(event, key)) return true;
    if (FIRST.has(actionOf("edit", chordOf(event)) ?? "")) return own(event, key);
    if (keys.tookKey(event, key)) return true;
    return own(event, key) || tools(event, key);
  }, {
    onUp: (event, key) => {
      if (key === " ") env.setSpaceHeld(false);
      if (key === "alt") env.setAltHeld(false);
      env.setBefore(false);
    },
  });

  return keys;
}
