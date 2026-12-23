// The edit stage's work, wired (index.tsx renders it): its state (editor_state.ts), what it does as
// it renders (editor_effects.ts), and the actions each part of it makes -- the pointer, the layers,
// the anchors, the tools' ctx, the flips and turns, the background, the selection, the menus and
// the keys -- each handed what it needs. Every part reaches a later one at call time (`late`).

import { useEffect, useLayoutEffect } from "../../../vendor/hooks.module.js";
import { number } from "../../../ui/fields.js";
import { useView } from "./view.js";
import type { View } from "./view.js";
import { useKeptWork } from "./keptwork.js";
import type { KeptWork } from "./keptwork.js";
import { useColours } from "./colours.js";
import type { Colours } from "./colours.js";
import { makePointer } from "./pointer.js";
import type { Pointer } from "./pointer.js";
import { makeLayering } from "./layering.js";
import type { Layering } from "./layering.js";
import { makePlacing } from "./placing.js";
import type { Placing } from "./placing.js";
import { makeTransforming } from "./transforming.js";
import type { Transforming } from "./transforming.js";
import { setCanvas, useCanvasSizing } from "./canvas_sizing.js";
import type { CanvasSizing } from "./canvas_sizing.js";
import { makeActions } from "./actions.js";
import type { Actions } from "./actions.js";
import { makeSelecting } from "./selecting.js";
import type { Selecting } from "./selecting.js";
import { makeMenus } from "./frame_menus.js";
import type { Menus } from "./frame_menus.js";
import { useEditKeys } from "./editkeys.js";
import { useFilmPlay } from "./film_play.js";
import type { FilmPlay } from "./film_play.js";
import type { EditKeys } from "./editkeys.js";
import { turnBy } from "./model/transform.js";
import { toggled } from "../../../lib/collections.js";
import * as marks from "./anchors.js";
import type { Marks } from "./anchors.js";
import { resizeKnobs } from "./settings.js";
import type { ResizeKnobs } from "./settings.js";
import { effectiveTool, makeToolCtx } from "./editor_ctx.js";
import { useCanvasDraw, useFramesLoad, useKeepCentre, useNormaliseAsk, useResizePreview, useSetLoad, useSizeSurvey } from "./editor_effects.js";
import { useEditorState } from "./editor_state.js";
import { replacesNow } from "./save_choice.js";
import { removalOf } from "./remove_frames.js";
import { useBgPreview } from "./bg_preview.js";
import type { BgPreview } from "./bg_preview.js";
import { useStrays } from "./strays.js";
import type { Strays } from "./strays.js";
import type { EditStageProps, EditorState } from "./editor_state.js";
import { toolById } from "./tools/index.js";
import type { Tool, ToolCtx } from "./tools/index.js";
import type { Frame } from "./model/types.js";

// The parts' actions, made on every render.
export type Work = {
  pointer: Pointer; layering: Layering; placing: Placing; ctx: ToolCtx; transforming: Transforming;
  actions: Actions; selecting: Selecting; menus: Menus; applyTurn: () => void; applyCanvas: () => void; toggleChecked: (index: number) => void;
};

export type Editor = EditorState & {
  frame: Frame | null;
  held: Marks;
  resizeNow: ResizeKnobs | null;
  isResizeReady: boolean;
  // The size asked for is on the canvas: the save writes it, or (`isResizePreview`) the size tab is
  // open and only its resize would make it.
  isSizeShown: boolean;
  isResizePreview: boolean;
  showSaved: boolean;
  resizeInfo: Answer<"previewResize"> | null;
  // What the canvas tool holds.
  sizing: CanvasSizing;
  bgShown: BgPreview | null;
  strays: Strays;
  film: FilmPlay;
  view: View;
  kept: KeptWork;
  colours: Colours;
  work: Work;
  keys: EditKeys;
};

const toolOf = (s: EditorState): Tool => toolById(s.settings.tool);

// Whether a background removal is keyed here and saved as the set's next version: in a host that
// keeps versions and makes takes of the set (A1).
const keysHereOf = (s: EditorState): boolean => !!(s.onDerive && s.version);

// What the handlers bound once read at the moment they run, written on every render.
function writeLive(s: EditorState): void {
  s.live.current = {
    settings: s.settings, zoom: s.zoom, pan: s.pan, active: s.active, checked: s.checked, bgPreview: s.bgPreview,
    comparing: s.comparing, spaceHeld: s.spaceHeld, altHeld: s.altHeld, frames: s.frames, corners: s.corners, loop: s.loop,
    solo: s.solo, turnText: s.turnText, sides: s.sides, marksShown: s.shown.includes("anchors"), keysHere: keysHereOf(s),
    replace: replacesNow(s.saveChoice), isAi: s.isAi,
  };
  s.surveyRef.current = s.survey;
}

function makeWork(s: EditorState, view: View, kept: KeptWork, frame: Frame | null, held: Marks, sizing: CanvasSizing): Work {
  const frameCount = () => s.frames.length;
  const pointer = makePointer({ ...s, ...kept, effectiveTool: () => effectiveTool(s), zoomBy: view.zoomBy, late: () => ({ ctx, openFrameMenu: (press) => { if (!s.live.current.isAi) menus.openFrameMenu(press); } }) });
  const { finishOps, targetFrames, targetIndices } = pointer;
  const layering = makeLayering({ ...s, finishOps, frameCount, keepSoon: kept.keepSoon });
  const placing = makePlacing({ ...s, capture: pointer.capture, pixelAt: pointer.pixelAt, targetIndices });
  const ctx = makeToolCtx(s, pointer, placing, () => ({ selecting, transforming, applyTurn, applyCanvas }));
  s.ctxRef.current = ctx;
  const turningEnv = { ...s, ctx, finishOps, frameCount, targetFrames, targetIndices };
  const transforming = makeTransforming(turningEnv);
  const applyCanvas = () => { void setCanvas(turningEnv, s, sizing.room); };
  // The free turn waiting, applied as the quick ones are.
  const applyTurn = () => {
    const angle = number(s.live.current.turnText);
    s.setTurnText("");
    if ((angle ?? 0) % 360) transforming.byKey(turnBy(angle));
  };
  const actions = makeActions({ ...s, finishOps, keepWork: kept.keepWork, survey: s.survey, targetIndices, saveMade: (made) => menus.save(made) });
  const selecting = makeSelecting({ ...s, ctx, finishOps, frame, targetFrames, targetIndices });
  const toggleChecked = (index: number) => s.setChecked((was) => toggled(was, index));
  const menus = makeMenus({
    ...s, ...placing, ...selecting, actualSize: view.actualSize, fit: view.fit, anchorActs: placing.anchorActs, checkAll: pointer.checkAll,
    colourAt: pointer.colourAt, ctx, effectiveTool: () => effectiveTool(s), finishOps, frame, held, keepWork: kept.keepWork,
    removeBackground: actions.removeBackground,
    late: () => ({ chosenTool: toolOf(s), toggleChecked, transforming, askTurn: s.setTurnAsk, askCrop: s.setCropAsk, askRemove: s.setRemoveAsk }),
  });
  return { pointer, layering, placing, ctx, transforming, actions, selecting, menus, applyTurn, applyCanvas, toggleChecked };
}

function useWorkKeys(s: EditorState, view: View, work: Work, colours: Colours, film: FilmPlay): EditKeys {
  const { selecting, layering, pointer } = work;
  return useEditKeys({
    ...s, ...selecting, actualSize: view.actualSize, fit: view.fit, zoomBy: view.zoomBy, checkAll: pointer.checkAll,
    layering, transforming: work.transforming, stepFrame: work.menus.stepFrame, setBefore: colours.setBefore, togglePlay: film.toggle,
    renameActive: () => s.setNameAsk({ id: s.store.layout.active!, n: Date.now() }), // the layout always has an active layer
    // Del on the filmstrip: the checked frames, else the one on show; only where versions are kept.
    askRemove: () => { if (keysHereOf(s) && s.frames.length > 1) s.setRemoveAsk(removalOf(s.active, s.checked)); },
  });
}

export function useEditor(props: EditStageProps): Editor {
  const s = useEditorState(props);
  const frame = s.store.frames.get(s.active) || null;
  const held = s.store.anchors || marks.empty();
  const resizeNow = resizeKnobs(s.settings.resize);
  // A custom size half typed in is not a size yet.
  const isResizeReady = !!resizeNow && ("art" in resizeNow || (resizeNow.width >= 1 && resizeNow.height >= 1));
  const isSizeShown = isResizeReady && !s.isAi && s.settings.tool !== "canvas" && (!s.onDerive || s.shown.includes("size"));
  const isResizePreview = isSizeShown && !!s.onDerive;
  const showSaved = isSizeShown && s.sizeView === "saved";
  writeLive(s);
  const kept = useKeptWork({ ...s, bump: s.bump });
  useSetLoad(s);
  const view = useView(s);
  useFramesLoad(s, view.fit);
  const colours = useColours(s, kept.keepWork);
  // Another way has another canvas: it is drawn again, and fitted to the room it has.
  useCanvasDraw(s, frame, showSaved, `${colours.stamp}:${s.isAi}`);
  useLayoutEffect(() => view.fit(frame), [s.isAi]);
  useKeepCentre(s, frame);
  const resizeInfo = useResizePreview(s, resizeNow, isResizeReady);
  useSizeSurvey(s);
  useNormaliseAsk(s);
  const bgShown = useBgPreview(s, frame);
  const film = useFilmPlay(s);
  const sizing = useCanvasSizing(s, frame, view);
  const work = makeWork(s, view, kept, frame, held, sizing);
  const strays = useStrays(s, work.pointer.targetIndices());
  // The tool or the frame changes: a turn waiting is dropped.
  // Before the next event, not after the paint: a typed angle must not be wiped by a late reset.
  useLayoutEffect(() => s.setTurnText(""), [s.settings.tool, s.active]);
  const keys = useWorkKeys(s, view, work, colours, film);
  // The set bar's "recolour…": the colours tab, shown.
  useEffect(() => { if (s.recolourAsk) { s.redraw.change({ way: "hand" }); s.showTab("colours"); } }, [s.recolourAsk]);
  return { ...s, frame, held, resizeNow, isResizeReady, isSizeShown, isResizePreview, showSaved, resizeInfo, sizing, bgShown, strays, film, view, kept, colours, work, keys };
}
