"use strict";

// The edit stage: a workspace from docs/spec/new_partial_design.html. A tool rail
// (hand, restore brush, eraser, colour brush, magic eraser), an options bar
// that follows the tool, the frame on a checkerboard at its own pixels,
// a properties panel where background removal is an explicit action -- on
// this frame or on a checked batch -- with the frame's history beside it,
// and a filmstrip of every frame underneath.
//
// This module is the workspace's state and its pointer and keyboard work:
// zoom and pan, the batch, and handing the pointer to the tool in hand. Each
// tool is a record in tools/ (what it does on a press, a drag, a key; its
// options); this file reaches tools only through those records and gives
// them a `ctx`. The frames themselves and their history live in store.js,
// the arithmetic in pixels.js and tools/paint.js, and the bars, panel and
// filmstrip are props-only components beside this file. Save sends, per touched frame, the key's knobs and the
// two layers as PNGs; the server keys the frame again with the same
// library call and bakes the layers in.
//
// A host that keeps frame sets passes `onDerive(body)`: "remove background"
// and "resize" then leave these frames alone and hand it the hand work with
// the key or the size, for a new set made from this one. Without it the key
// lands here, undoably, and the size is applied when the frames are saved.

import { useEffect, useLayoutEffect, useRef, useState } from "../../../vendor/hooks.module.js";
import { html } from "../../../lib/html.js";
import { ContextMenu, Segmented, ZoomBox } from "../components.js";
import { SizeStrip } from "./sizestrip.js";
import * as api from "../api.js";
import { useBanner } from "../../../ui/banner.js";
import { remember, remembered } from "../stage_hooks.js";
import { percent } from "../sizes.js";
import { fullRect, nearbyShades, unionRect } from "./pixels.js";
import { composite, layerFor } from "./model/layers.js";
import { redoable, slotOf, undoable } from "./model/layout.js";
import { makeLayering } from "./layering.js";
import { LayersStrip } from "./layers_strip.js";
import { layerMenu } from "./menus.js";
import * as marks from "./anchors.js";
import { makePlacing } from "./placing.js";
import { beginEdit } from "./model/session.js";
import { makePointer } from "./pointer.js";
import { LoopPopover, SizeGuides, TransformBox } from "./overlays.js";
import { angleOf, makeTransforming } from "./transforming.js";
import { TurnDialog } from "./transform_dialog.js";
import { turnBy } from "./model/transform.js";
import { findItem } from "../../../ui/menus.js";
import { number } from "../../../ui/fields.js";
import { makeActions } from "./actions.js";
import { makeView } from "./view.js";
import { useKeptWork } from "./keptwork.js";
import { makeSelecting } from "./selecting.js";
import { makeMenus } from "./frame_menus.js";
import { makeKeys } from "./editkeys.js";
import * as sel from "./select.js";
import { toolById } from "./tools/index.js";
import {
  SETTINGS,
  bgKnobs,
  canRedo,
  canUndo,
  ensureLoaded,
  jumpTo,
  exportStore,
  normaliseKnobs,
  recallSettings,
  rememberSettings,
  resizeKnobs,
  storeFor,
  touched,
} from "./store.js";
import { OptionsBar, ToolRail } from "./toolbars.js";
import { DEFAULT_DOCKS, EditPanel, TAB_IDS } from "./panel.js";
import { conformDocks, showTab as showIn, shownTabs } from "../../../ui/panel_tabs.js";
import { APPLY } from "./anchors.js";
import { Filmstrip } from "./filmstrip.js";
import { CompareView, VARIANTS } from "./compare.js";
import { ResizedView } from "./resized.js";
import { IconGrid, IconX } from "../../../ui/icons.js";
import { Loading } from "../../../ui/empty.js";

// From this zoom a pixel is big enough for the grid between pixels to be worth drawing.
const GRID_ZOOM = 8;

// `Normalise`, when the host passes one with `onDerive`, is the dialog behind the size strip's
// "normalise…"; it is handed the knobs, the hand work and what to derive with. `sizeAsk` is a count
// the host raises to open it from outside (the set bar's "character size…").
// `standing` ({name, height}) is the catalog height of the character the set belongs to, offered as a target.
export function EditStage({ stage, onSaved, onContinue, onDerive, Normalise = null, standing = null, MenuButton = null, sizeAsk = 0 }) {
  const folder = stage.input;
  const store = storeFor(folder, stage.revision);
  const [frames, setFrames] = useState([]);
  const [active, setActive] = useState(0);
  const [checked, setChecked] = useState(() => new Set());
  const [settings, setSettingsState] = useState(() => {
    const now = recallSettings();
    return {
      ...now, bg: { ...now.bg }, resize: { ...now.resize }, character: { ...now.character }, anchors: { ...now.anchors },
      select: { ...now.select }, transform: { ...now.transform },
    };
  });
  // The transform tool's free turn as typed or dragged ("" when none is waiting), and the "turn by…"
  // dialog when a menu asked for it: { indices } or { every }.
  const [turnText, setTurnText] = useState("");
  const [turnAsk, setTurnAsk] = useState(null);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [previewMask, setPreviewMask] = useState(false);
  // The layer shown on its own (alt+click its eye), the layers strip open, and a layer whose name
  // is asked for (F2, the menu's rename): { id, n }.
  const [solo, setSolo] = useState(null);
  const [stripOpen, setStripOpenState] = useState(() => remembered("edit.layers", { open: true }).open);
  const setStripOpen = (open) => {
    remember("edit.layers", { open });
    setStripOpenState(open);
  };
  const [nameAsk, setNameAsk] = useState(null);
  // Where the panel's tabs sit (ui/panel_tabs.js): the person's, in every project.
  const [docks, setDocksState] = useState(() => conformDocks(remembered("edit.docks", { docks: [], folded: false }, { global: true }), TAB_IDS, DEFAULT_DOCKS));
  const setDocks = (next) => {
    remember("edit.docks", next, { global: true });
    setDocksState(next);
  };
  const showTab = (id) => setDocksState((was) => {
    const next = showIn(was, id);
    remember("edit.docks", next, { global: true });
    return next;
  });
  const shown = shownTabs(docks);
  // The last batch checked that was not every frame, for the scope row's "checked" after "this frame".
  const lastChecked = useRef(new Set());
  const [comparing, setComparing] = useState(false);
  // "saved" shows the frame at the size it will be saved at, when a size is set.
  const [sizeView, setSizeView] = useState("source");
  const [resizeInfo, setResizeInfo] = useState(null);
  // How tall the character is in each frame (size.py), and whether the normalise dialog is up.
  const [survey, setSurvey] = useState(null);
  const [normalising, setNormalising] = useState(false);
  // Whether this set is measured at all: an item or a tile has no character, so it can be turned off.
  const [measure, setMeasureState] = useState(() => !remembered("edit.measure", { off: [] }).off.includes(folder));
  const setMeasure = (on) => {
    const off = remembered("edit.measure", { off: [] }).off.filter((f) => f !== folder);
    remember("edit.measure", { off: on ? off : [...off, folder] });
    setMeasureState(on);
    if (!on) setSurvey(null);
  };
  // A box being dragged out with the anchors tool: [x, y, w, h] until the pointer lifts.
  const [draft, setDraft] = useState(null);
  // A polygon being clicked out (its corners and where the pointer is), the loop being drawn with the
  // freehand shape and the finished loop waiting to be accepted: all in the frame's pixels.
  const [corners, setCorners] = useState(null);
  const [rubber, setRubber] = useState(null);
  const [lasso, setLasso] = useState(null);
  const [loop, setLoop] = useState(null);
  const lassoPts = useRef([]);
  const lastCorner = useRef(null);
  const [spaceHeld, setSpaceHeld] = useState(false);
  const [altHeld, setAltHeld] = useState(false);
  const [hovering, setHovering] = useState(false);
  const [hover, setHover] = useState(null); // the pixel the picker last read, for its nearby shades
  const [selLoop, setSelLoop] = useState(null); // the lasso's loop while it is drawn, in frame pixels
  // The right-click menu up (menus.js): { at, on: "canvas" | "tile" | "mark", ... }.
  const [menu, setMenu] = useState(null);
  // A right press on the frame that has not moved yet: a still click opens the menu, a drag is the
  // tool's own right drag (the pencil erases).
  const rightPress = useRef(null);
  // A colour picker's pipette, armed (ColorBox onSample): the next click on the frame is its colour.
  const sampler = useRef(null);
  const [sampling, setSampling] = useState(false);
  const sample = (s) => {
    sampler.current = s;
    setSampling(!!s);
  };
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(store.saved);
  const [tick, setTick] = useState(0);
  const showBanner = useBanner();

  const viewport = useRef(null);
  const canvas = useRef(null);
  const cursorEl = useRef(null);
  // The readout chip and its swatch, written as the pointer moves rather than rendered.
  const readoutEl = useRef(null);
  const readoutSwatch = useRef(null);
  const readoutText = useRef(null);
  const display = useRef(null);
  const dirty = useRef(null);
  const raf = useRef(0);
  // What the press in progress is doing -- a stroke, a pan, a box being dragged -- as the tool
  // that started it returned it: { move(sample), end(), coalesced }.
  const gesture = useRef(null);
  const fitted = useRef(null);
  // Fresh values for the keyboard and pointer handlers, which are bound once.
  const live = useRef({});
  const ctxRef = useRef(null);
  const surveyRef = useRef(null);
  live.current = { settings, zoom, pan, active, checked, previewMask, comparing, spaceHeld, altHeld, frames, corners, loop, solo, turnText, marksShown: shown.includes("anchors") };
  surveyRef.current = survey;

  const setSettings = (patch) => {
    setSettingsState((was) => {
      const next = {
        ...was,
        ...patch,
        bg: { ...was.bg, ...(patch.bg || {}) },
        resize: { ...was.resize, ...(patch.resize || {}) },
        character: { ...was.character, ...(patch.character || {}) },
        anchors: { ...was.anchors, ...(patch.anchors || {}) },
        select: { ...was.select, ...(patch.select || {}) },
        transform: { ...was.transform, ...(patch.transform || {}) },
      };
      Object.assign(SETTINGS, next);
      rememberSettings(next);
      return next;
    });
  };
  const setBg = (patch) => setSettings({ bg: patch });
  const setCharacter = (patch) => setSettings({ character: patch });
  const setAnchors = (patch) => setSettings({ anchors: patch });
  const setSelect = (patch) => setSettings({ select: patch });
  // A new size makes what was saved out of date, so the button saves again;
  // unless the size is a new set's, when the save never carries it.
  const setResize = (patch) => {
    setSettings({ resize: patch });
    if (onDerive) return;
    store.saved = false;
    setSaved(false);
  };

  const frame = store.frames.get(active) || null;
  const resizeNow = resizeKnobs(settings.resize);
  const resizeKey = JSON.stringify(resizeNow);
  // A custom size half typed in is not a size yet.
  const resizeReady = !!resizeNow && (!!resizeNow.art || (resizeNow.width >= 1 && resizeNow.height >= 1));
  const showSaved = resizeReady && sizeView === "saved";
  // The tool in effect: the hand while space is held, the tool's `alt` while alt is.
  const effectiveTool = () => {
    const { settings: s, spaceHeld: space, altHeld: alt } = live.current;
    if (space) return "hand";
    const chosen = toolById(s.tool);
    return alt && chosen.alt ? chosen.alt : chosen.id;
  };
  const bump = () => setTick((t) => t + 1);
  const { keep, keepWork, keepSoon } = useKeptWork({ store, folder, stage, setBusy, setSaved, showBanner, bump });

  useEffect(() => {
    api.edit
      .frames()
      .then((data) => {
        if (!store.anchors) {
          store.anchors = marks.fromServer(data.anchors, data.frames);
          store.anchored = !marks.isEmpty(store.anchors);
        }
        setFrames(data.frames);
      })
      .catch((error) => showBanner.error(error));
  }, []);

  // The active frame: load it, fit it the first time its size is seen.
  useEffect(() => {
    let cancelled = false;
    ensureLoaded(folder, active)
      .then((loaded) => {
        if (cancelled) return;
        const size = loaded.width + "x" + loaded.height;
        if (fitted.current !== size) {
          fitted.current = size;
          fit(loaded);
        }
        bump();
      })
      .catch((error) => showBanner.error(error));
    return () => {
      cancelled = true;
    };
  }, [folder, active]);

  // A partial batch is kept, so the scope row's "checked" can put it back after "this frame".
  useEffect(() => {
    if (checked.size > 0 && checked.size < frames.length) lastChecked.current = checked;
  }, [checked, frames.length]);

  // Checked frames are stroke targets, so they have to be in memory.
  useEffect(() => {
    checked.forEach((index) => {
      ensureLoaded(folder, index).then(bump).catch((error) => showBanner.error(error));
    });
  }, [checked]);

  // Draw the whole active frame whenever something other than a stroke
  // changed it; strokes draw their own dirty rects as they go. Closing
  // compare mounts a fresh canvas, which needs drawing too.
  useLayoutEffect(() => {
    if (!frame || !canvas.current) return;
    if (canvas.current.width !== frame.width || canvas.current.height !== frame.height) {
      canvas.current.width = frame.width;
      canvas.current.height = frame.height;
    }
    const ctx = canvas.current.getContext("2d");
    display.current = ctx.createImageData(frame.width, frame.height);
    composite(frame, display.current, fullRect(frame), { only: shownAlone(frame) });
    ctx.putImageData(display.current, 0, 0);
  }, [frame, frame && frame.version, previewMask, solo, comparing, showSaved, tick]);

  // A frame whose size changes under the canvas (a turn, its undo, a grown set) keeps its middle
  // where it was on screen.
  const shownSize = useRef(null);
  useLayoutEffect(() => {
    if (!frame) return;
    const was = shownSize.current;
    shownSize.current = { active, w: frame.width, h: frame.height };
    if (!was || was.active !== active || (was.w === frame.width && was.h === frame.height)) return;
    setPan((p) => ({ x: p.x - ((frame.width - was.w) * zoom) / 2, y: p.y - ((frame.height - was.h) * zoom) / 2 }));
  }, [frame, frame && frame.width, frame && frame.height, active]);

  // The set as the save would size it, for the readout and the saved-size view.
  // The trim box and the grid are the whole set's, so the hand work goes up with
  // it; after a pause, since a stroke or a typed size comes in bursts.
  useEffect(() => {
    if (!resizeReady || !frames.length) {
      setResizeInfo(null);
      return undefined;
    }
    let cancelled = false;
    const timer = setTimeout(() => {
      api.edit
        .resized(active, exportStore(store), resizeNow, stage.revision)
        .then((answer) => !cancelled && setResizeInfo(answer))
        .catch((error) => {
          if (cancelled) return;
          setResizeInfo(null);
          showBanner.error(error);
        });
    }, 400);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [resizeKey, active, frames.length, tick]);

  // The character in every frame. The hand work goes up with it, since the silhouette is what
  // the cut leaves; the server measures a frame once per state of its work, so only what was
  // touched since the last look costs anything. After a pause, as a stroke comes in bursts.
  // Not while busy: a set being made from this one changes the frames under the look.
  const characterKey = JSON.stringify(normaliseKnobs(settings.character, {}, standing));
  useEffect(() => {
    if (!frames.length || !measure || busy) return undefined;
    let cancelled = false;
    const timer = setTimeout(() => {
      api.edit
        .size(exportStore(store), normaliseKnobs(settings.character, {}, standing), stage.revision)
        .then((answer) => !cancelled && setSurvey(answer))
        .catch((error) => !cancelled && showBanner.error(error));
    }, 600);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [characterKey, frames.length, tick, measure, busy]);

  // Picks saved with "normalise on save" come here once, to the dialog for them.
  useEffect(() => {
    if (!Normalise || !onDerive || !survey || !survey.flagged.length) return;
    if (!remembered("size.arm", { armed: false }).armed) return;
    remember("size.arm", { armed: false });
    setNormalising(true);
  }, [survey]);

  // The set bar's "character size…".
  useEffect(() => {
    if (!sizeAsk) return;
    if (!measure) showBanner.error("character size is off for this set; turn it on in the size strip");
    else if (Normalise && onDerive) setNormalising(true);
  }, [sizeAsk]);

  // The layer drawn on its own: the one soloed, else the cut while the background fold shows the mask.
  const shownAlone = (f) => {
    const { solo: alone, previewMask: masked } = live.current;
    if (alone && slotOf(store.layout, alone)) return alone;
    return masked ? layerFor(f, "cut").id : null;
  };

  const markDirty = (rect) => {
    dirty.current = unionRect(dirty.current, rect);
    if (!raf.current) raf.current = requestAnimationFrame(flushDraw);
  };

  const flushDraw = () => {
    raf.current = 0;
    const rect = dirty.current;
    dirty.current = null;
    const f = store.frames.get(live.current.active);
    if (!rect || !f || !display.current || !canvas.current) return;
    composite(f, display.current, rect, { only: shownAlone(f) });
    canvas.current.getContext("2d").putImageData(display.current, 0, 0, rect.x, rect.y, rect.w, rect.h);
  };

  // ---- zoom and pan (view.js)

  const { fit, zoomBy, actualSize } = makeView({
    active,
    live,
    pan,
    setCorners,
    setLasso,
    setLoop,
    setPan,
    setRubber,
    setZoom,
    settings,
    viewport,
    zoom,
  });

  // ---- pointer work (pointer.js)

  const { viewportPoint, pixelAt, targetFrames, checkAll, targetIndices, finishOps, colourAt, readPixel, framePalette, capture, startPan, onPointerDown, takeSample, onPointerMove, onPointerUp, onWheel } = makePointer({
    active,
    bump,
    canvas,
    checked,
    cursorEl,
    dirty,
    display,
    effectiveTool,
    gesture,
    keepSoon,
    live,
    raf,
    readoutEl,
    readoutSwatch,
    readoutText,
    rightPress,
    sample,
    sampler,
    setChecked,
    setHover,
    setPan,
    setSaved,
    showBanner,
    store,
    viewport,
    zoomBy,
    late: () => ({ ctx, openFrameMenu }),
  });

  // ---- the layers strip (layering.js)

  const layering = makeLayering({ bump, finishOps, folder, frameCount: () => frames.length, keepSoon, setBusy, showBanner, store });
  const toggleSolo = (id) => setSolo((was) => (was === id ? null : id));
  const layerActs = {
    ...layering,
    onSolo: toggleSolo,
    onMenu: (id, at) => setMenu({ on: "layer", id, at }),
  };
  const layerMenuProps = (m) => {
    const slot = slotOf(store.layout, m.id);
    if (!slot) return { label: "layer menu", items: [] };
    const others = [...checked].filter((i) => i !== active);
    return layerMenu({
      slot, solo: solo === slot.id, canMerge: layering.canMerge(slot.id), canRemove: layering.canRemove(slot.id),
      checked: others.length, busy,
    }, {
      ...layering,
      rename: (id) => setNameAsk({ id, n: Date.now() }),
      solo: toggleSolo,
      clearHere: (id) => frame && layering.clear(id, [frame]),
      clearChecked: (id) => layering.clear(id, [frame, ...others.map((i) => store.frames.get(i))].filter(Boolean)),
    });
  };
  const activeSlot = slotOf(store.layout, store.layout.active);

  // ---- anchors (placing.js)

  const held = store.anchors || marks.empty();
  const { frameIndices, anchorTargets, setHeld, currentMarks, snapshot, stepMarks, frameSize, surveyed, clampPair, clampBox, clampShape, pointName, put, BOX_KINDS, cornerNear, startPlacing, placingGesture, keepPlacing, endPlacing, addCorner, closePolygon, moveCorner, loopShape, acceptLoop, anchorActs, nudge } = makePlacing({
    store, live, surveyRef, setSaved, bump, showTab, setAnchors, showBanner, capture, pixelAt, targetIndices, lassoPts, lastCorner, setDraft, setLasso, setLoop, setCorners, setRubber,
  });

  // ---- what a tool gets (tools/index.js)

  // A tool's way to the frames (doc), the canvas (view), the settings, the selection, the anchors'
  // placing work and the banner; tools/index.js says what each holds.
  const ctx = {
    doc: {
      frame: () => store.frames.get(live.current.active),
      targets: targetFrames,
      // A tool changed `rect` of a frame: drawn at once if it is the frame on the canvas.
      edit: (frames, roles) => beginEdit(frames, roles, (f, rect) => f.index === live.current.active && markDirty(rect)),
      commit: (session, label) => finishOps(session.commit(label)),
    },
    view: { pixelAt, colourAt, capture, startPan, zoom: () => live.current.zoom },
    settings: { get: () => live.current.settings, set: setSettings },
    ui: { banner: showBanner },
    // Reached at call time: the selection's actions are made further down (selecting.js).
    selection: { pick: (pick, how) => pickSelection(pick, how), nudge: (dx, dy) => nudgeSelection(dx, dy), loop: setSelLoop },
    anchors: {
      start: startPlacing,
      corners: () => live.current.corners,
      loop: () => live.current.loop,
      history: (which) => store[which] || [],
      rubber: (p) => setRubber([Math.round(p.x), Math.round(p.y)]),
      dropDraft: () => {
        setCorners(null);
        setRubber(null);
        setLoop(null);
      },
      dropCorner: () => {
        const rest = live.current.corners.slice(0, -1);
        setCorners(rest.length ? rest : null);
      },
      closePolygon,
      acceptLoop,
      nudge,
      stepMarks,
      acts: anchorActs,
    },
    // Reached at call time: the transform's work is made just below (transforming.js).
    transform: {
      angle: () => number(live.current.turnText) || 0,
      setAngle: (a) => setTurnText(String(angleOf(a))),
      centre: () => {
        const box = transforming.boxOf(store.frames.get(live.current.active));
        return box && { x: box.x + box.w / 2, y: box.y + box.h / 2 };
      },
      pending: () => !!(number(live.current.turnText) % 360),
      apply: () => applyTurn(),
      cancel: () => setTurnText(""),
    },
  };
  ctxRef.current = ctx;

  // ---- flips and turns (transforming.js)

  const transforming = makeTransforming({
    bump, ctx, finishOps, folder, frameCount: () => frames.length, live, setBusy, showBanner, store, targetFrames, targetIndices,
  });
  // The free turn waiting, applied on what the tool's "apply to" says.
  function applyTurn() {
    const a = number(live.current.turnText);
    setTurnText("");
    if (a % 360) transforming.apply(turnBy(a), live.current.settings.transform.on);
  }
  // The tool or the frame changes: a turn waiting is dropped.
  // Before the next event, not after the paint: a typed angle must not be wiped by a late reset.
  useLayoutEffect(() => setTurnText(""), [settings.tool, active]);

  // ---- actions (actions.js)

  const { removeBackground, derive, resizeSet, report } = makeActions({
    finishOps,
    folder,
    frame,
    frames,
    keepWork,
    live,
    onDerive,
    setBusy,
    showBanner,
    stage,
    store,
    survey,
    targetIndices,
  });

  // ---- the selection (select.js) (selecting.js)

  const { pickSelection, selectNow, invertSelection, dropSelection, nudgeSelection, onSelection, reset, step, undo, redo } = makeSelecting({
    bump,
    ctx,
    ctxRef,
    finishOps,
    frame,
    live,
    store,
    targetFrames,
    late: () => ({ selectionHere }),
  });

  // ---- the right-click menus (menus.js) (frame_menus.js)

  const { menuActs, openFrameMenu, copyPng, menuProps, jumpHistory, stepFrame, save, saveAndContinue } = makeMenus({
    active,
    actualSize,
    anchorActs,
    busy,
    canvas,
    checkAll,
    checked,
    colourAt,
    ctx,
    currentMarks,
    dropSelection,
    effectiveTool,
    finishOps,
    fit,
    frame,
    frameIndices,
    frames,
    held,
    invertSelection,
    keepWork,
    live,
    onContinue,
    onDerive,
    onSaved,
    onSelection,
    pickSelection,
    redo,
    removeBackground,
    saved,
    setActive,
    setAnchors,
    setBg,
    setBusy,
    setChecked,
    setHeld,
    setMenu,
    setSaved,
    setSettings,
    settings,
    showBanner,
    snapshot,
    stage,
    store,
    survey,
    surveyed,
    undo,
    late: () => ({ chosenTool, toggleChecked, transforming, askTurn: setTurnAsk }),
  });

  // ---- keys (editkeys.js)

  const { selectionHere, tookKey } = makeKeys({
    actualSize,
    checkAll,
    ctxRef,
    dropSelection,
    fit,
    invertSelection,
    live,
    onSelection,
    redo,
    sample,
    sampler,
    setAltHeld,
    setComparing,
    setSettings,
    setSpaceHeld,
    step,
    stepFrame,
    store,
    transforming,
    undo,
    zoomBy,
    layering,
    renameActive: () => setNameAsk({ id: store.layout.active, n: Date.now() }),
  });

  // ---- derived

  const current = effectiveTool();
  const currentTool = toolById(current);
  const shades = currentTool.id === "picker" && hover && display.current
    ? nearbyShades(display.current, hover.x, hover.y, settings.pickerWindow, settings.pickerClose)
    : null;
  const chosenTool = toolById(settings.tool);
  const batch = checked.size > 1 || (checked.size === 1 && !checked.has(active));
  const batchCount = targetIndices().length;
  const target = batchCount > 1 ? `${batchCount} frames` : "this frame";
  // A brush's circle is its size at the zoom; the pencil's and picker's square is the pixels it covers.
  const pixelLike = currentTool.cursor === "pixel";
  const cursorSide = currentTool.cursor
    ? pixelLike ? currentTool.cursorSide(settings) * zoom : Math.max(4, currentTool.cursorSide(settings) * zoom)
    : 0;

  // Compare keys the frame under the panel's knobs, each method and grid in turn.
  const knobsFor = (variant) => bgKnobs({ ...settings.bg, method: variant.method, grid: variant.grid });
  const compareKey = JSON.stringify({ ...bgKnobs(settings.bg), method: null, grid: null });
  const bgGrid = settings.bg.grid === "auto" ? "auto" : "off";
  const inUse = (VARIANTS.find((v) => v.method === settings.bg.method && v.grid === bgGrid) || {}).id;
  const useVariant = (variant) => {
    const patch = { method: variant.method, grid: variant.grid };
    setBg(patch);
    setComparing(false);
    removeBackground(patch);
  };

  // The transform tool: the box on the canvas, and the frame as a free turn waiting would leave it,
  // made again only when the angle, the frame or the tool's knobs change.
  const turnAngle = number(turnText) || 0;
  const turnBox = current === "transform" && frame ? transforming.boxOf(frame) : null;
  const previewKey = turnBox && turnAngle % 360 ? JSON.stringify([active, frame.version, frame.width, frame.selectionCount, turnAngle, settings.transform]) : "";
  const previewRef = useRef({ key: "", preview: null });
  if (previewRef.current.key !== previewKey) previewRef.current = { key: previewKey, preview: previewKey ? transforming.previewOf(frame, turnAngle) : null };
  const turnPreview = previewRef.current.preview;
  const transformBar = {
    text: turnText, setText: setTurnText, count: batchCount, pending: !!(turnAngle % 360),
    run: (spec) => transforming.apply(spec, settings.transform.on), apply: applyTurn, cancel: () => setTurnText(""),
  };

  // Source to edit, saved size to see what the save writes; only with a size set.
  const sizeToggle =
    resizeReady &&
    // Inside the viewport, whose pointerdown would start a stroke and capture the click.
    html`<div class="hud bottom-centre" onPointerDown=${(event) => event.stopPropagation()}>
      <${Segmented} className="size-toggle" label="show the frame at" value=${sizeView} onChange=${setSizeView}
        options=${[["saved", "saved size"], ["source", "source"]]} />
    </div>`;

  const toggleChecked = (index) =>
    setChecked((was) => {
      const next = new Set(was);
      next.has(index) ? next.delete(index) : next.add(index);
      return next;
    });

  // ---- the panel's tabs (panel.js)

  // A frame's picture as the filmstrip shows it: its edited pixels once touched, else the server's.
  const thumbOf = (index) => {
    const loaded = store.frames.get(index);
    return loaded && loaded.thumb ? loaded.thumb : api.edit.sourceUrl(index, 128, store.revision);
  };
  // Whether the frame as it came has no see-through pixel: only then is there a background to key
  // for the method tiles (a cut frame is refused). Worked out once per frame.
  const opaqueSource = (f) => {
    if (f.opaqueSource === undefined) {
      f.opaqueSource = true;
      for (let i = 3; i < f.orig.length; i += 4) {
        if (f.orig[i] < 255) {
          f.opaqueSource = false;
          break;
        }
      }
    }
    return f.opaqueSource;
  };
  // Cleaned: a frame held with a key or hand work.
  const cleaned = new Set([...store.frames.values()].filter((f) => f.sourceOp || touched(f)).map((f) => f.index));
  // The scope row of background and selection is the batch itself (this frame and the checked ones,
  // as the filmstrip's checks say): "this frame" unchecks, "checked" puts back the last partial batch,
  // "all" checks every frame. It reads the checks, as the filmstrip's count does.
  const lastBatch = checked.size > 0 && checked.size < frames.length ? checked : lastChecked.current;
  const frameScope = {
    label: "work on",
    lead: "on",
    value: frames.length > 0 && checked.size === frames.length ? "all" : checked.size > 0 ? "checked" : "frame",
    options: [
      ["frame", "this frame"],
      { value: "checked", label: `checked ${lastBatch.size}`, disabled: lastBatch.size === 0 },
      ["all", `all ${frames.length}`],
    ],
    onChange: (to) => {
      if (to === "frame") setChecked(new Set());
      else if (to === "all") checkAll();
      else setChecked(new Set(lastBatch));
    },
  };
  // The steps of every frame held and of the set's layers, oldest first: what "the set" lists. A
  // step done on several frames at once (a transform's `group`) is one row, as undo takes it.
  const setSteps = () => {
    const steps = [];
    const groups = new Map();
    for (const f of store.frames.values()) {
      f.ops.forEach((op, i) => {
        if (i === 0) return;
        const target = { index: f.index, cursor: i + 1 };
        const grouped = op.group != null ? groups.get(op.group) : null;
        if (grouped) {
          grouped.targets.push(target);
          grouped.label = `${grouped.targets.length} frames · ${op.label}`;
          return;
        }
        const step = {
          key: `${f.index}:${op.seq}`, seq: op.seq, at: op.at, label: `frame ${f.index + 1} · ${op.label}`,
          targets: [target], on: i === f.cursor - 1, undone: i >= f.cursor,
        };
        if (op.group != null) groups.set(op.group, step);
        steps.push(step);
      });
    }
    store.layout.ops.forEach((op, i) => {
      steps.push({
        key: `layout:${op.seq}`, seq: op.seq, at: op.at, label: `layers · ${op.type}`,
        targets: null, on: i === store.layout.cursor - 1, undone: i >= store.layout.cursor,
      });
    });
    return steps.sort((a, b) => a.seq - b.seq);
  };
  // Every frame of a step to it, the first of them shown.
  const jumpAt = (targets) => {
    const moved = targets.map((t) => [store.frames.get(t.index), t.cursor]).filter(([f]) => f);
    if (!moved.length) return;
    moved.forEach(([f, cursor]) => jumpTo(f, cursor));
    finishOps(moved.map(([f]) => f));
    setActive(targets[0].index);
  };
  const canUndoNow = canUndo(frame) || !!undoable(store.layout) || (!!chosenTool.history && chosenTool.history.can(ctx, -1));
  const canRedoNow = canRedo(frame) || !!redoable(store.layout) || (!!chosenTool.history && chosenTool.history.can(ctx, 1));

  return html`<div class="edit-page">
    <${OptionsBar}
      tool=${currentTool}
      settings=${settings}
      setSettings=${setSettings}
      canUndo=${canUndoNow}
      canRedo=${canRedoNow}
      onUndo=${undo}
      onRedo=${redo}
      checkedCount=${checked.size}
      palette=${framePalette}
      sample=${sample}
      shades=${shades}
      transform=${transformBar}
    />

    <div class="edit-body">
      <${ToolRail} current=${current} onPick=${(id) => setSettings({ tool: id })} />
      <${LayersStrip} layout=${store.layout} frame=${frame} solo=${solo} acts=${layerActs} open=${stripOpen} onOpen=${setStripOpen}
        stamp=${`${tick}:${frame ? frame.version : 0}:${store.layout.version}`} nameAsk=${nameAsk} />

      ${comparing && frame
        ? html`<${CompareView}
            index=${active}
            frame=${frame}
            frameCount=${frames.length}
            knobsFor=${knobsFor}
            baseKey=${compareKey}
            inUse=${inUse}
            busy=${busy}
            onUse=${useVariant}
            onClose=${() => setComparing(false)}
          />`
        : showSaved
        ? html`<${ResizedView} preview=${resizeInfo} index=${active} frameCount=${frames.length}>
            ${sizeToggle}
          <//>`
        : html`<div
        class=${"edit-viewport" + (sampling ? " sampling" : currentTool.viewClass ? " " + currentTool.viewClass : "")}
        ref=${viewport}
        onPointerDown=${onPointerDown}
        onMouseDown=${(event) => event.button === 1 && event.preventDefault()}
        onPointerMove=${onPointerMove}
        onPointerUp=${onPointerUp}
        onPointerCancel=${onPointerUp}
        onLostPointerCapture=${onPointerUp}
        onPointerLeave=${() => setHovering(false)}
        onPointerEnter=${() => setHovering(true)}
        onWheel=${onWheel}
        onContextMenu=${(event) => event.preventDefault()}
      >
        ${frame &&
        html`<div
          class=${"frame-wrap" + (turnPreview ? " previewing" : "")}
          style=${`left:${pan.x}px;top:${pan.y}px;width:${frame.width * zoom}px;height:${frame.height * zoom}px`}
        >
          <canvas class="pixels" ref=${canvas}></canvas>
          ${(frame.selection || selLoop) &&
            html`<${sel.SelectionAnts} path=${frame.selectionPath} loop=${selLoop} zoom=${zoom} />`}
          ${settings.pixelGrid && zoom >= GRID_ZOOM &&
            html`<div class="pixel-grid" style=${`background-size:${zoom}px ${zoom}px`}></div>`}
          ${turnBox && html`<${TransformBox} box=${turnBox} angle=${turnAngle} zoom=${zoom} preview=${turnPreview} />`}
          ${settings.guides && survey && survey.frames[active] &&
            html`<${SizeGuides} survey=${survey} index=${active} zoom=${zoom} />`}
          ${(current === "anchors" || shown.includes("anchors")) &&
            html`<${marks.AnchorLayer} entry=${marks.entryOf(held, active)} draft=${draft} draftKind=${settings.anchors.place}
              draftShape=${settings.anchors.shape} corners=${corners} cursor=${rubber} lasso=${lasso}
              pending=${loop ? loopShape() : null}
              width=${frame.width} height=${frame.height} zoom=${zoom}
              selected=${settings.anchors.place === "point" ? "point:" + settings.anchors.point : settings.anchors.place} />`}
        </div>`}
        ${currentTool.cursor && !sampling &&
        html`<div class=${"brush-cursor" + (pixelLike ? " pixel" : "")} ref=${cursorEl}
             style=${`width:${cursorSide}px;height:${cursorSide}px;display:${hovering ? "block" : "none"}`}></div>`}
        ${loop &&
        html`<${LoopPopover} count=${loop.length} corners=${(loopShape() || { points: [] }).points.length}
          simplify=${settings.anchors.simplify} onSimplify=${(simplify) => setAnchors({ simplify })}
          convex=${settings.anchors.convex} onConvex=${(convex) => setAnchors({ convex })}
          onAgain=${() => setLoop(null)} onAccept=${acceptLoop} />`}
        <div class="hud top-left">
          <span class="hud-chip">frame ${active + 1} / ${frames.length}</span>
          ${frame && html`<span class="hud-chip">${frame.width}×${frame.height}</span>`}
          ${resizeReady && resizeInfo &&
          html`<button type="button" class="hud-chip saved-size" title="the size every frame is saved at"
                       onPointerDown=${(event) => event.stopPropagation()}
                       onClick=${() => showTab("size")}>→ ${resizeInfo.to[0]}×${resizeInfo.to[1]}</button>`}
          ${batch && html`<span class="hud-chip batch">batch · ${batchCount} frames</span>`}
          ${activeSlot && !activeSlot.visible && current !== "hand" &&
          html`<span class="hud-chip layer-note warn" onPointerDown=${(event) => event.stopPropagation()}>
            ${activeSlot.name} is hidden; strokes won't show
            <button type="button" class="hud-link" onClick=${() => layering.toggle(activeSlot.id)}>show it</button>
          </span>`}
          ${solo && slotOf(store.layout, solo) &&
          html`<span class="hud-chip layer-note" onPointerDown=${(event) => event.stopPropagation()}>
            showing only ${slotOf(store.layout, solo).name}
            <button type="button" class="hud-link" onClick=${() => setSolo(null)}>show all</button>
          </span>`}
          ${frame && frame.selection &&
          html`<span class="hud-chip selected" onPointerDown=${(event) => event.stopPropagation()}>
            <button type="button" class="sel-count" title="pixels selected on this frame; click for the selection tab"
                    onClick=${() => showTab("selection")}>${frame.selectionCount} px selected</button>
            <button type="button" class="deselect" title="deselect (ctrl+d)" aria-label="deselect" onClick=${dropSelection}><${IconX} size="xs" /></button>
          </span>`}
          ${survey && survey.frames[active] && survey.frames[active].height > 0 &&
          html`<button type="button" class=${"hud-chip size-chip" + (survey.frames[active].off ? " warn" : "")}
                       title="how tall the character is in this frame, against the set's median; click for the guides"
                       onPointerDown=${(event) => event.stopPropagation()}
                       onClick=${() => setSettings({ guides: !settings.guides })}>
            character ${survey.frames[active].height} px${survey.frames[active].off ? ` · ${percent(survey.frames[active].drift)} of the set` : ""}
          </button>`}
          <span class="hud-chip readout" ref=${readoutEl} style="visibility:hidden">
            <i class="readout-swatch" ref=${readoutSwatch}></i><span ref=${readoutText}></span>
          </span>
        </div>
        <${ZoomBox} className="hud bottom-right" zoom=${zoom} onZoom=${zoomBy} keys onPointerDown=${(event) => event.stopPropagation()}>
          <span class="vsep"></span>
          <button type="button" class="fit" title="real size (1)" onClick=${() => actualSize(frame)}>1:1</button>
          <button type="button" class="fit" title="fit (0)" onClick=${() => fit(frame)}>fit</button>
          <span class="vsep"></span>
          <button type="button" class=${"gridtoggle" + (settings.pixelGrid ? " on" : "")} title="pixel grid, from 8× (#)" aria-pressed=${settings.pixelGrid}
                  onClick=${() => setSettings({ pixelGrid: !settings.pixelGrid })}><${IconGrid} size="sm" /></button>
        <//>
        <div class="hud bottom-left hud-hint">${currentTool.hint}${frame && frame.selection && !/ctrl\+d/.test(currentTool.hint) ? " · inside the selection · ctrl+d deselects" : ""}</div>
        ${!frame && html`<${Loading} inline className="hud centre">reading the frame…<//>`}
        ${sizeToggle}
      </div>`}

      <${EditPanel}
        layout=${docks}
        onLayout=${setDocks}
        dots=${{
          selection: frame && frame.selection ? ["info", "pixels selected on this frame"] : null,
          anchors: frame && marks.countOf(held, "all", active) === 0 ? ["warn", "this frame has no anchors"] : null,
        }}
        parts=${{
          background: {
            bg: settings.bg, setBg, busy, hasFrame: !!frame, target, previewMask, derives: !!onDerive,
            palette: framePalette, sample, scope: frameScope,
            onTogglePreview: () => setPreviewMask((p) => !p),
            comparing, onToggleCompare: () => setComparing((c) => !c),
            onRemove: () => removeBackground(),
            more: settings.moreKnobs, onToggleMore: () => setSettings({ moreKnobs: !settings.moreKnobs }),
            keyed: frame && !busy && opaqueSource(frame) ? (method) => api.edit.keyed(active, bgKnobs({ ...settings.bg, method, grid: "off" })) : null,
            thumbKey: `${active}:${!!frame}:${compareKey}`,
          },
          selection: {
            select: settings.select, setSelect, how: settings.selectHow, setHow: (selectHow) => setSettings({ selectHow }),
            count: frame ? frame.selectionCount || 0 : 0, active,
            outline: store.outline || null, target, hasFrame: !!frame, scope: frameScope,
            colour: settings.colour, setColour: (colour) => setSettings({ colour }), palette: framePalette, sample,
            onSelect: selectNow, onInvert: invertSelection, onNone: dropSelection, onAct: onSelection,
          },
          size: {
            resize: settings.resize, setResize, info: resizeReady ? resizeInfo : null, frameCount: frames.length,
            derives: !!onDerive, ready: resizeReady, busy, onResize: resizeSet, thumb: thumbOf(active),
          },
          anchors: {
            held, active, size: frame ? { width: frame.width, height: frame.height } : null, anchors: settings.anchors,
            setAnchors, act: anchorActs, frameCount: frames.length, MenuButton,
            scope: {
              label: "place marks on", lead: "on", value: settings.anchors.apply,
              options: APPLY.map(([key, text]) => [key, key === "checked" ? `checked ${checked.size}` : key === "all" ? `all ${frames.length}` : text]),
              onChange: (apply) => setAnchors({ apply }),
            },
          },
          frames: {
            frames, cleaned, checked, active, thumbOf, onToggle: toggleChecked,
            onCheckAll: checkAll, onCheckNone: () => setChecked(new Set()),
            onCheckUncleaned: () => setChecked(new Set(frames.map((f) => f.index).filter((i) => !cleaned.has(i)))),
            onResetChecked: () => [...checked].forEach((i) => menuActs.resetOn(i)),
          },
          history: {
            frame, onJump: jumpHistory, steps: setSteps(), onJumpAt: jumpAt,
            onUndo: undo, onRedo: redo, canUndo: canUndoNow, canRedo: canRedoNow,
          },
        }}
        foot=${{ canReset: touched(frame), onReset: reset, busy, saved, keep, onSaveAndContinue: saveAndContinue }}
      />
    </div>

    <${SizeStrip} measure=${measure} onMeasure=${setMeasure} survey=${survey} active=${active} onPick=${setActive}
      guides=${settings.guides} onGuides=${(guides) => setSettings({ guides })}
      canNormalise=${!!(onDerive && Normalise)} busy=${busy} onNormalise=${() => setNormalising(true)} onReport=${report} />
    <${Filmstrip}
      frames=${frames}
      held=${store.frames}
      revision=${store.revision}
      active=${active}
      checked=${checked}
      sizes=${survey ? survey.frames : null}
      marks=${marks.isEmpty(held) ? null : new Set(Object.keys(held.frames).map(Number))}
      painted=${activeSlot ? { name: activeSlot.name, frames: layering.paintedFrames(activeSlot.id) } : null}
      onSelect=${setActive}
      onToggleChecked=${toggleChecked}
      onCheckAll=${checkAll}
      onClearChecked=${() => setChecked(new Set())}
      onMenu=${(index, at) => setMenu({ on: "tile", at, index })}
    />
    ${normalising && Normalise &&
      html`<${Normalise}
        character=${settings.character}
        standing=${standing}
        frames=${frames}
        revision=${stage.revision}
        hands=${() => exportStore(store)}
        busy=${busy}
        onClose=${() => setNormalising(false)}
        onKnobs=${setCharacter}
        onNormalise=${async (knobs) => {
          await derive({ op: "normalise", normalise: knobs });
          setNormalising(false);
        }}
      />`}
    ${menu && html`<${ContextMenu} at=${menu.at} ...${(menu.on === "layer" ? layerMenuProps : menuProps)(menu)} onClose=${() => setMenu(null)}
      onPick=${(id) => { const item = findItem((menu.on === "layer" ? layerMenuProps : menuProps)(menu).items, id); if (item) item.run(); }} />`}
    ${turnAsk && html`<${TurnDialog}
      count=${turnAsk.every ? frames.length : turnAsk.indices ? turnAsk.indices.length : batchCount}
      choose=${!!turnAsk.every} edges=${settings.transform.edges} pixels=${settings.transform.pixels}
      onClose=${() => setTurnAsk(null)}
      onApply=${(spec, knobs) => {
        setSettings({ transform: knobs });
        // From the frame's menu, on the selection as the keys would; from a tile's, on the frames it names.
        const on = turnAsk.every ? "every" : !turnAsk.indices && frame && frame.selection ? "selection" : "frame";
        transforming.apply(spec, on, turnAsk.indices || null, knobs);
      }} />`}
  </div>`;
}
