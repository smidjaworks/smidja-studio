// The editor's own state, a hook per part (editor_state.ts gathers them in useEditorState): the settings
// and their setters, where the panel's tabs sit, the layers strip open, whether the set is
// measured, a colour picker's pipette, the anchors' half-made shapes, and the refs the canvas
// work writes through.

import { useRef, useState } from "../../../vendor/hooks.module.js";
import { remember, remembered } from "../stage_hooks.js";
import { conformDocks, laidOut, showTab as showIn, shownTabs } from "../../../ui/panel_tabs.js";
import { useLowWindow } from "../../../lib/low_window.js";
import type { DockLayout } from "../../../ui/panel_tabs.js";
import type { Sampler } from "../../../ui/color_box.js";
import { SETTINGS, copied, patched, recallSettings, rememberSettings } from "./settings.js";
import type { AnchorSettings, BgSettings, CharacterSettings, EditSettings, ResizeSettings, SettingsPatch } from "./settings.js";
import type { SelectRule } from "./select.js";
import { DEFAULT_DOCKS, TABS, TAB_IDS } from "./panel.js";
import type { EditStore } from "./store.js";
import type { Gesture } from "./tools/index.js";
import type { RightPress } from "./pointer.js";
import type { Rect } from "./model/types.js";
import type { Over } from "../../../shared/colour_paint.js";

export type SettingsState = {
  settings: EditSettings;
  setSettings: (patch: SettingsPatch) => void;
  setBg: (patch: Partial<BgSettings>) => void;
  setCharacter: (patch: Partial<CharacterSettings>) => void;
  setAnchors: (patch: Partial<AnchorSettings>) => void;
  setSelect: (patch: Partial<SelectRule>) => void;
  setResize: (patch: Partial<ResizeSettings>) => void;
};

// The settings, kept in the module (settings.ts) and remembered as they change.
export function useEditSettings(store: EditStore, isDeriving: boolean, setSaved: StateSetter<boolean>): SettingsState {
  const [settings, setSettingsState] = useState<EditSettings>(() => copied(recallSettings()));
  const setSettings = (patch: SettingsPatch) => {
    setSettingsState((was) => {
      const next = patched(was, patch);
      Object.assign(SETTINGS, next);
      rememberSettings(next);
      return next;
    });
  };
  return {
    settings,
    setSettings,
    setBg: (patch) => setSettings({ bg: patch }),
    setCharacter: (patch) => setSettings({ character: patch }),
    setAnchors: (patch) => setSettings({ anchors: patch }),
    setSelect: (patch) => setSettings({ select: patch }),
    // A new size makes what was saved out of date, so the button saves again;
    // unless the size is a new set's, when the save never carries it.
    setResize: (patch) => {
      setSettings({ resize: patch });
      if (isDeriving) return;
      store.saved = false;
      setSaved(false);
    },
  };
}

// Every key a kept layout may hold: what is read back is laid over this, and a key it lacks is dropped.
const noDocks = (): DockLayout => ({ docks: [], folded: false, solo: "", front: "" });

export type DocksState = { docks: DockLayout; setDocks: (next: DockLayout) => void; showTab: (id: string) => void; shown: string[]; isLow: boolean };

// Where the panel's tabs sit (ui/panel_tabs.tsx): the person's, in every project. In a low window one
// dock is open at a time (`isLow`), so `shown` is what is on screen.
export function useDocks(): DocksState {
  const isLow = useLowWindow();
  const [docks, setDocksState] = useState<DockLayout>(() => conformDocks(remembered("edit.docks", noDocks(), { global: true }), TAB_IDS, DEFAULT_DOCKS));
  const setDocks = (next: DockLayout) => {
    remember("edit.docks", next, { global: true });
    setDocksState(next);
  };
  const showTab = (id: string) => setDocksState((was) => {
    const next = showIn(was, id, TABS.some((tab) => tab.id === id && tab.solo));
    remember("edit.docks", next, { global: true });
    return next;
  });
  return { docks, setDocks, showTab, shown: shownTabs(laidOut(docks, isLow)), isLow };
}

// A take of the set is its next version (sets and characters canvas 2026-11-22, A1); "save as a new
// set…" beside a take's button asks a name first: what the take is (`body`, a derive's op and
// knobs) and the name offered.
export type NewSetAsk = { body: { op: string; [knob: string]: unknown }; name: string };
export type NewSetAskState = { newSetAsk: NewSetAsk | null; setNewSetAsk: (ask: NewSetAsk | null) => void };

export function useNewSetAsk(): NewSetAskState {
  const [newSetAsk, setNewSetAsk] = useState<NewSetAsk | null>(null);
  return { newSetAsk, setNewSetAsk };
}

// The layers strip open, remembered.
export function useStripOpen(): { stripOpen: boolean; setStripOpen: (open: boolean) => void } {
  const [stripOpen, setStripOpenState] = useState(() => remembered("edit.layers", { open: true }).open);
  const setStripOpen = (open: boolean) => {
    remember("edit.layers", { open });
    setStripOpenState(open);
  };
  return { stripOpen, setStripOpen };
}

const noneOff = (): { off: string[] } => ({ off: [] });

// Whether this set is measured at all: an item or a tile has no character, so it can be turned off.
export function useMeasure(folder: string, onOff: () => void): { measure: boolean; setMeasure: (on: boolean) => void } {
  const [measure, setMeasureState] = useState(() => !remembered("edit.measure", noneOff()).off.includes(folder));
  const setMeasure = (on: boolean) => {
    const off = remembered("edit.measure", noneOff()).off.filter((f) => f !== folder);
    remember("edit.measure", { off: on ? off : [...off, folder] });
    setMeasureState(on);
    if (!on) onOff();
  };
  return { measure, setMeasure };
}

export type SamplerState = { sampler: { current: Sampler | null }; sampling: boolean; sample: (sampler: Sampler | null) => void };

// A colour picker's pipette, armed (ColorBox onSample): the next click on the frame is its colour.
export function useSampler(): SamplerState {
  const sampler = useRef<Sampler | null>(null);
  const [sampling, setSampling] = useState(false);
  const sample = (armed: Sampler | null) => {
    sampler.current = armed;
    setSampling(!!armed);
  };
  return { sampler, sampling, sample };
}

export type DraftState = {
  draft: number[] | null; setDraft: StateSetter<number[] | null>;
  corners: number[][] | null; setCorners: StateSetter<number[][] | null>;
  rubber: number[] | null; setRubber: StateSetter<number[] | null>;
  lasso: number[][] | null; setLasso: StateSetter<number[][] | null>;
  loop: number[][] | null; setLoop: StateSetter<number[][] | null>;
  lassoPts: { current: number[][] }; lastCorner: { current: number | null };
};

// A box being dragged out with the anchors tool ([x, y, w, h] until the pointer lifts), a polygon
// being clicked out (its corners and where the pointer is), the loop being drawn with the freehand
// shape and the finished loop waiting to be accepted: all in the frame's pixels.
export function useAnchorDrafts(): DraftState {
  const [draft, setDraft] = useState<number[] | null>(null);
  const [corners, setCorners] = useState<number[][] | null>(null);
  const [rubber, setRubber] = useState<number[] | null>(null);
  const [lasso, setLasso] = useState<number[][] | null>(null);
  const [loop, setLoop] = useState<number[][] | null>(null);
  const lassoPts = useRef<number[][]>([]);
  const lastCorner = useRef<number | null>(null);
  return { draft, setDraft, corners, setCorners, rubber, setRubber, lasso, setLasso, loop, setLoop, lassoPts, lastCorner };
}

export type CanvasRefs = {
  viewport: { current: HTMLDivElement | null };
  canvas: { current: HTMLCanvasElement | null };
  cursorEl: { current: HTMLDivElement | null };
  readoutEl: { current: HTMLSpanElement | null };
  readoutSwatch: { current: HTMLElement | null };
  readoutText: { current: HTMLSpanElement | null };
  display: { current: ImageData | null };
  over: { current: Over | null };
  dirty: { current: Rect | null };
  raf: { current: number };
  gesture: { current: Gesture | null };
  rightPress: { current: RightPress | null };
  fitted: { current: string | null };
};

// The elements the pointer writes to (the readout chip and its swatch are written as the pointer
// moves rather than rendered), the frame's picture as drawn, the rect waiting to be drawn, and what
// the press in progress is doing -- a stroke, a pan, a box being dragged -- as the tool that
// started it returned it. `over` is what is laid over the picture as it goes to the canvas, never
// into `display`, which the tools read: recolour's preview (colours.ts). A right press that has not moved yet: a still click opens the menu, a
// drag is the tool's own right drag (the pencil erases).
export function useCanvasRefs(): CanvasRefs {
  return {
    viewport: useRef<HTMLDivElement | null>(null),
    canvas: useRef<HTMLCanvasElement | null>(null),
    cursorEl: useRef<HTMLDivElement | null>(null),
    readoutEl: useRef<HTMLSpanElement | null>(null),
    readoutSwatch: useRef<HTMLElement | null>(null),
    readoutText: useRef<HTMLSpanElement | null>(null),
    display: useRef<ImageData | null>(null),
    over: useRef<Over | null>(null),
    dirty: useRef<Rect | null>(null),
    raf: useRef(0),
    gesture: useRef<Gesture | null>(null),
    rightPress: useRef<RightPress | null>(null),
    fitted: useRef<string | null>(null),
  };
}
