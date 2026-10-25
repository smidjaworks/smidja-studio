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

import { useEffect, useLayoutEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../html.js";
import { Check, ContextMenu, Segmented, Slider, ZoomBox } from "../../components.js";
import { SizeStrip } from "./sizestrip.js";
import * as api from "../../api.js";
import { useBanner } from "../../banner.js";
import { remember, remembered } from "../../hooks.js";
import { percent } from "../../sizes.js";
import { fullRect, hexToRgb, imageDataOf, nearbyShades, thumbOf, topColours, unionRect } from "./pixels.js";
import { composite } from "./model/layers.js";
import * as marks from "./anchors.js";
import * as sel from "./select.js";
import { TOOLS, toolById } from "./tools/index.js";
import {
  SETTINGS,
  applyKey,
  bgKnobs,
  canRedo,
  canUndo,
  dirtyWork,
  ensureLoaded,
  exportStore,
  jumpTo,
  normaliseKnobs,
  recallSettings,
  rememberSettings,
  resetFrame,
  resizeKnobs,
  restoreFrame,
  storeFor,
  recordPixels,
  touched,
} from "./store.js";
import { OptionsBar, ToolRail } from "./toolbars.js";
import { EditPanel } from "./panel.js";
import { useKeys } from "../../keys.js";
import { Filmstrip } from "./filmstrip.js";
import { CompareView, VARIANTS } from "./compare.js";
import { canvasMenu, markAt, markMenu, tileMenu } from "./menus.js";
import { ResizedView } from "./resized.js";
import { plural } from "../../format.js";

const MIN_ZOOM = 0.25;
const MAX_ZOOM = 32;
// From this zoom a pixel is big enough for the grid between pixels to be worth drawing.
const GRID_ZOOM = 8;

function pct(share) {
  return `${Math.round(share * 100)}%`;
}

// The freehand loop waiting to be accepted: how finely the outline follows it, whether it is taken
// as its convex hull, and what it became.
function LoopPopover({ count, corners, simplify, onSimplify, convex, onConvex, onAgain, onAccept }) {
  return html`<div class="lasso-pop" role="group" aria-label="freehand shape" onPointerDown=${(e) => e.stopPropagation()}>
    <span class="option-label">freehand</span>
    <${Slider} layout="option" label="simplify" min="0" max="100" value=${simplify}
      onInput=${(e) => onSimplify(Number(e.currentTarget.value))} />
    <${Check} label="make convex" checked=${convex} onChange=${(e) => onConvex(e.currentTarget.checked)} />
    <span class="lasso-count">${count} points → ${corners} corners</span>
    <div class="pair">
      <button type="button" class="btn tonal small" onClick=${onAgain}>draw again</button>
      <button type="button" class="btn filled small" disabled=${corners < 3} onClick=${onAccept}>accept</button>
    </div>
  </div>`;
}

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
      select: { ...now.select },
    };
  });
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [previewMask, setPreviewMask] = useState(false);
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
  // The hand work kept on the server (work.py): { state: "kept" | "keeping" | "failed", at, error }.
  const [keep, setKeep] = useState(() => (store.keptAt ? { state: "kept", at: store.keptAt } : null));
  const keepTimer = useRef(0);
  const keeping = useRef(Promise.resolve());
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
  live.current = { settings, zoom, pan, active, checked, previewMask, comparing, spaceHeld, altHeld, frames, corners, loop };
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
      .catch((error) => showBanner(error, true));
  }, []);

  // The work kept for this set, picked up once per set and revision. Busy until it is: a save
  // before then would be made without what the page has not laid over its frames yet.
  useEffect(() => {
    if (store.restored) return;
    store.restored = true;
    setBusy(true);
    api.edit
      .work()
      .then(async (found) => {
        for (const [index, entry] of Object.entries(found.frames)) {
          const f = await ensureLoaded(folder, Number(index));
          if (storeFor(folder) !== store) return;
          await restoreFrame(f, entry);
          f.thumb = thumbOf(f);
        }
        if (found.set_aside.length) {
          showBanner(`kept work on ${plural(found.set_aside.length, "frame")} not put back: the frame changed since (${found.set_aside.join(", ")})`, true);
        }
        if (found.at) {
          store.keptAt = found.at;
          setKeep({ state: "kept", at: found.at });
        }
        // Cutouts saved from all of this work already: the button moves on.
        if (found.cutouts && !found.behind) {
          store.saved = true;
          setSaved(true);
        }
        bump();
      })
      .catch((error) => {
        store.restored = false;
        showBanner(error, true);
      })
      .finally(() => setBusy(false));
  }, []);

  // Keep what is left to keep on the way out of the page or the step.
  useEffect(() => {
    const flush = () => keepWork();
    window.addEventListener("pagehide", flush);
    return () => {
      window.removeEventListener("pagehide", flush);
      flush();
    };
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
      .catch((error) => showBanner(error, true));
    return () => {
      cancelled = true;
    };
  }, [folder, active]);

  // Checked frames are stroke targets, so they have to be in memory.
  useEffect(() => {
    checked.forEach((index) => {
      ensureLoaded(folder, index).then(bump).catch((error) => showBanner(error, true));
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
    composite(frame, display.current, fullRect(frame), { only: previewMask ? "mask" : null });
    ctx.putImageData(display.current, 0, 0);
  }, [frame, frame && frame.version, previewMask, comparing, showSaved, tick]);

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
          showBanner(error, true);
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
        .catch((error) => !cancelled && showBanner(error, true));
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
    if (!measure) showBanner("character size is off for this set; turn it on in the size strip", true);
    else if (Normalise && onDerive) setNormalising(true);
  }, [sizeAsk]);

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
    composite(f, display.current, rect, { only: live.current.previewMask ? "mask" : null });
    canvas.current.getContext("2d").putImageData(display.current, 0, 0, rect.x, rect.y, rect.w, rect.h);
  };

  // ---- zoom and pan

  function fit(f) {
    const v = viewport.current;
    if (!v || !f) return;
    const vw = v.clientWidth;
    const vh = v.clientHeight;
    let z = Math.min(MAX_ZOOM, (vw - 40) / f.width, (vh - 40) / f.height);
    z = z >= 1 ? Math.floor(z) : Math.max(MIN_ZOOM, z);
    setZoom(z);
    setPan({ x: Math.round((vw - f.width * z) / 2), y: Math.round((vh - f.height * z) / 2) });
  }

  function zoomBy(factor, centre) {
    const { zoom: z0, pan: p0 } = live.current;
    const v = viewport.current;
    if (!v) return; // compare or the saved size is showing, with no canvas to zoom
    const c = centre || { x: v.clientWidth / 2, y: v.clientHeight / 2 };
    let z = z0 * factor;
    // From 1x up, whole zooms only, so every pixel is the same size on screen; always a step.
    if (z >= 1) z = factor > 1 ? Math.max(Math.round(z), Math.floor(z0) + 1) : Math.min(Math.round(z), Math.ceil(z0) - 1);
    z = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, z));
    setPan({ x: c.x - ((c.x - p0.x) * z) / z0, y: c.y - ((c.y - p0.y) * z) / z0 });
    setZoom(z);
  }

  // The frame at one screen pixel to a pixel, in the middle: its real size.
  function actualSize(f) {
    const v = viewport.current;
    if (!v || !f) return;
    setZoom(1);
    setPan({ x: Math.round((v.clientWidth - f.width) / 2), y: Math.round((v.clientHeight - f.height) / 2) });
  }

  useEffect(() => {
    setCorners(null);
    setRubber(null);
    setLasso(null);
    setLoop(null);
  }, [settings.tool, settings.anchors.place, settings.anchors.shape, active]);

  // ---- pointer work

  const viewportPoint = (event) => {
    const r = viewport.current.getBoundingClientRect();
    return { x: event.clientX - r.left, y: event.clientY - r.top };
  };

  const pixelAt = (event) => {
    const r = canvas.current.getBoundingClientRect();
    const f = store.frames.get(live.current.active);
    return {
      x: ((event.clientX - r.left) / r.width) * f.width,
      y: ((event.clientY - r.top) / r.height) * f.height,
    };
  };

  // The frames a stroke or a key lands on: the active one and every
  // checked one that is loaded and the same size.
  const targetFrames = () => {
    const { active: a, checked: c } = live.current;
    const first = store.frames.get(a);
    if (!first) return [];
    const list = [first];
    c.forEach((index) => {
      const f = store.frames.get(index);
      if (f && f !== first && f.width === first.width && f.height === first.height) list.push(f);
    });
    return list;
  };

  // Read through `live`, so the keys' handler (bound once) checks the frames there are now.
  const checkAll = () => setChecked(new Set(live.current.frames.map((f) => f.index)));

  const targetIndices = () => {
    const { active: a, checked: c } = live.current;
    return [a, ...[...c].filter((i) => i !== a)];
  };

  // Send the frames changed since they were last kept, one send after another. Whatever save or
  // a new set does next waits for it, so it is made of the work as it is on screen.
  function keepWork() {
    clearTimeout(keepTimer.current);
    keeping.current = keeping.current.then(async () => {
      const { frames: changed, versions } = dirtyWork(store);
      if (!versions.size) return;
      setKeep((was) => ({ ...was, state: "keeping" }));
      try {
        const answer = await api.edit.keep(changed, stage.revision);
        versions.forEach((version, f) => (f.kept = version));
        store.keptAt = answer.at;
        setKeep({ state: "kept", at: answer.at });
      } catch (error) {
        setKeep({ state: "failed", error: error.message || String(error) });
      }
    });
    return keeping.current;
  }

  const keepSoon = () => {
    clearTimeout(keepTimer.current);
    keepTimer.current = setTimeout(keepWork, 600);
  };

  // After an op landed on some frames: new thumbs, a fresh full draw. What was
  // saved no longer says what is on the canvas, so the button saves again.
  // The work is kept a moment later, so a burst of strokes is one send.
  const finishOps = (touchedFrames) => {
    if (store.saved) {
      store.saved = false;
      setSaved(false);
    }
    touchedFrames.forEach((f) => {
      f.version++;
      f.thumb = thumbOf(f);
    });
    keepSoon();
    if (raf.current) {
      cancelAnimationFrame(raf.current);
      raf.current = 0;
      dirty.current = null;
    }
    bump();
  };

  // The colour of the pixel under the pointer as the frame shows it; null off the frame or where
  // nothing is drawn.
  function colourAt(p) {
    const f = store.frames.get(live.current.active);
    const x = Math.floor(p.x);
    const y = Math.floor(p.y);
    if (!f || !display.current || x < 0 || y < 0 || x >= f.width || y >= f.height) return null;
    const j = (y * f.width + x) * 4;
    const d = display.current.data;
    return { x, y, alpha: d[j + 3], hex: "#" + [d[j], d[j + 1], d[j + 2]].map((v) => Math.round(v).toString(16).padStart(2, "0")).join("") };
  }

  // The chip in the corner: which pixel the pointer is on and what colour it is.
  function readPixel(event) {
    if (!readoutEl.current || !canvas.current) return;
    const at = colourAt(pixelAt(event));
    readoutEl.current.style.visibility = at ? "visible" : "hidden";
    if (!at) return;
    // The picker's shades follow the pointer; they stay where it left when it goes to the bar.
    if (effectiveTool() === "picker") setHover((was) => (was && was.x === at.x && was.y === at.y ? was : { x: at.x, y: at.y }));
    readoutSwatch.current.style.background = at.alpha ? at.hex : "transparent";
    readoutText.current.textContent = `x ${at.x} · y ${at.y} · ${at.alpha ? at.hex.slice(1) : "clear"}`;
  }

  // The frame's own colours, read as a colour picker opens.
  const framePalette = () => topColours(display.current);

  const capture = (event) => viewport.current.setPointerCapture(event.pointerId);

  // A pan: the gesture the hand returns, and the middle button's under any tool.
  const startPan = (event) => {
    const from = viewportPoint(event);
    const pan0 = live.current.pan;
    capture(event);
    return {
      move(sample) {
        const p = viewportPoint(sample);
        setPan({ x: pan0.x + (p.x - from.x), y: pan0.y + (p.y - from.y) });
      },
      end() {},
    };
  };

  const onPointerDown = (event) => {
    // The middle button pans under any tool, as in Figma.
    if (event.button === 1) {
      event.preventDefault();
      gesture.current = startPan(event);
      return;
    }
    const tool = toolById(effectiveTool());
    const loaded = !!store.frames.get(live.current.active);
    const p = loaded && canvas.current ? pixelAt(event) : null;
    if (event.button === 2) {
      rightPress.current = { x: event.clientX, y: event.clientY, p, tool, event };
      capture(event);
      return;
    }
    if (event.button !== 0) return;
    if (sampler.current) {
      takeSample(event, p);
      return;
    }
    if (!p && !tool.withoutFrame) return;
    gesture.current = tool.down(ctx, event, p) || null;
  };

  // A click with a colour picker's pipette armed: the pixel's colour, if it has one. No mousedown
  // follows, so the picker keeps the focus and stays open; a see-through pixel keeps it armed (the
  // press goes no further, where the picker would hear it as a press elsewhere), off the frame gives up.
  function takeSample(event, p) {
    event.preventDefault();
    const at = p && colourAt(p);
    if (at && at.alpha) {
      sampler.current.take(at.hex);
      sample(null);
    } else if (at) {
      event.stopPropagation();
      showBanner("that pixel is see-through; click one with a colour, or esc", true);
    } else {
      sampler.current.cancel();
      sample(null);
    }
  }

  const onPointerMove = (event) => {
    readPixel(event);
    const tool = toolById(effectiveTool());
    const loaded = canvas.current && store.frames.get(live.current.active);
    const right = rightPress.current;
    if (right && Math.hypot(event.clientX - right.x, event.clientY - right.y) > 3) {
      // Moved: no menu. The tool's right drag starts where the press was.
      rightPress.current = null;
      if (right.tool.rightDown && right.p) {
        gesture.current = right.tool.rightDown(ctx, right.event, right.p) || null;
      }
    }
    if (sampler.current && loaded && !gesture.current) {
      const at = colourAt(pixelAt(event));
      if (at && at.alpha) sampler.current.preview(at.hex);
    }
    if (cursorEl.current) {
      const p = viewportPoint(event);
      const now = live.current;
      if (tool.cursor === "pixel") {
        // The square follows the pixel the pointer is on, not the pointer.
        if (loaded) {
          const at = pixelAt(event);
          const reach = (tool.cursorSide(now.settings) - 1) >> 1;
          cursorEl.current.style.left = now.pan.x + (Math.floor(at.x) - reach) * now.zoom + "px";
          cursorEl.current.style.top = now.pan.y + (Math.floor(at.y) - reach) * now.zoom + "px";
        }
      } else {
        cursorEl.current.style.left = p.x + "px";
        cursorEl.current.style.top = p.y + "px";
      }
    }
    const going = gesture.current;
    if (going) {
      const samples = going.coalesced && event.getCoalescedEvents ? event.getCoalescedEvents() : [];
      for (const sample of samples.length ? samples : [event]) going.move(sample);
      return;
    }
    if (tool.hover && loaded) tool.hover(ctx, pixelAt(event));
  };

  // Up, cancelled or capture lost (which follows an up): the gesture ends once. A right press let
  // go where it was is the frame's menu.
  const onPointerUp = (event) => {
    const right = rightPress.current;
    rightPress.current = null;
    if (right && event && event.type === "pointerup") openFrameMenu(right);
    const going = gesture.current;
    gesture.current = null;
    if (going) going.end();
  };

  const onWheel = (event) => {
    event.preventDefault();
    zoomBy(event.deltaY < 0 ? 1.25 : 0.8, viewportPoint(event));
  };

  // ---- anchors

  const held = store.anchors || marks.empty();
  const frameIndices = () => live.current.frames.map((f) => f.index);
  // The frames a mark lands on, by the options bar's "apply to".
  const anchorTargets = () => {
    const apply = live.current.settings.anchors.apply;
    if (apply === "all") return frameIndices();
    if (apply === "checked") return targetIndices();
    return [live.current.active];
  };
  const setHeld = (next) => {
    store.anchors = next;
    if (store.saved) {
      store.saved = false;
      setSaved(false);
    }
    bump();
  };
  const currentMarks = () => store.anchors || marks.empty();
  // The marks before a gesture, so ctrl+z with the anchors tool in hand takes the gesture back.
  const snapshot = () => {
    store.anchorHistory = [...(store.anchorHistory || []).slice(-49), currentMarks()];
    store.anchorRedo = [];
  };
  const stepMarks = (from, to) => {
    const list = store[from] || [];
    if (!list.length) return false;
    store[to] = [...(store[to] || []), currentMarks()];
    store[from] = list.slice(0, -1);
    setHeld(list[list.length - 1]);
    return true;
  };
  const frameSize = () => {
    const f = store.frames.get(live.current.active);
    return f ? { width: f.width, height: f.height } : null;
  };
  const surveyed = (index) => {
    const f = surveyRef.current && surveyRef.current.frames[index];
    return f && f.height ? f : null;
  };
  const clampPair = (v, size) => [Math.max(0, Math.min(size.width, v[0])), Math.max(0, Math.min(size.height, v[1]))];
  const clampBox = (v, size) => {
    const x = Math.max(0, Math.min(size.width - 1, v[0]));
    const y = Math.max(0, Math.min(size.height - 1, v[1]));
    return [x, y, Math.max(1, Math.min(size.width - x, v[2])), Math.max(1, Math.min(size.height - y, v[3]))];
  };
  const clampShape = (v, size) => {
    if (Array.isArray(v)) return clampBox(v, size);
    if (v.points) return { ...v, points: v.points.map((q) => clampPair(q, size)) };
    return { ...v, box: clampBox(v.box, size) };
  };
  const pointName = () => live.current.settings.anchors.point || currentMarks().points[0] || "";

  // What the tool puts at a pixel; a pivot follows each target's feet when asked to.
  function put(kind, value, name = "") {
    const set = live.current.settings.anchors;
    const size = frameSize();
    if (!size) return;
    let make;
    if (kind === "pivot") {
      const at = clampPair(value, size);
      make = (index) => {
        const s = set.follow ? surveyed(index) : null;
        return s ? [at[0], s.foot + 1] : at;
      };
    } else if (kind === "point") {
      make = clampPair(value, size);
    } else {
      make = clampShape(value, size);
    }
    setHeld(marks.place(currentMarks(), anchorTargets(), kind, make, name));
  }

  const BOX_KINDS = ["hurtbox", "hitbox"];

  // The corner of a polygon within a few screen pixels of `p`, or -1.
  const cornerNear = (points, p) => points.findIndex((q) => Math.hypot(q[0] - p.x, q[1] - p.y) * live.current.zoom <= 9);

  // A press with the anchors tool; the gesture that follows its drag, or nothing for a click.
  function startPlacing(event, p) {
    const set = live.current.settings.anchors;
    const size = frameSize();
    const at = { x: Math.round(p.x), y: Math.round(p.y) };
    if (set.place === "point" && !pointName()) {
      setSettings({ section: "anchors" });
      showBanner("name a point in the anchors section first (hand, head, muzzle ...)", true);
      return null;
    }
    const kind = set.place;
    if (BOX_KINDS.includes(kind)) {
      // A polygon already there gives up a corner to a drag.
      const there = marks.entryOf(currentMarks(), live.current.active)[kind];
      const i = there && there.points && !live.current.corners ? cornerNear(there.points, p) : -1;
      if (i >= 0) {
        snapshot();
        capture(event);
        const corner = { kind, i };
        return { move: (sample) => moveCorner(corner, pixelAt(sample)), end() {} };
      }
      if (set.shape === "polygon") {
        addCorner(at);
        return null;
      }
      if (set.shape === "freehand") {
        lassoPts.current = [[p.x, p.y]];
        setLoop(null);
        setLasso([[p.x, p.y]]);
        return placingGesture(event, { kind, freehand: true });
      }
    }
    snapshot();
    const going = { kind, start: at, name: kind === "point" ? pointName() : "", shape: set.shape };
    if (BOX_KINDS.includes(kind)) setDraft(marks.boxBetween(at, at, size));
    else put(kind, [at.x, at.y], going.name);
    return placingGesture(event, going);
  }

  function placingGesture(event, going) {
    capture(event);
    return { move: (sample) => keepPlacing(going, pixelAt(sample)), end: () => endPlacing(going) };
  }

  function keepPlacing(going, p) {
    const size = frameSize();
    const at = { x: Math.round(p.x), y: Math.round(p.y) };
    if (going.freehand) {
      const last = lassoPts.current[lassoPts.current.length - 1];
      if (Math.hypot(last[0] - p.x, last[1] - p.y) * live.current.zoom >= 3) {
        lassoPts.current.push([p.x, p.y]);
        setLasso([...lassoPts.current]);
      }
    } else if (BOX_KINDS.includes(going.kind)) setDraft(marks.boxBetween(going.start, at, size));
    else put(going.kind, [at.x, at.y], going.name);
  }

  function endPlacing(going) {
    if (going.freehand) {
      const path = lassoPts.current;
      setLasso(null);
      if (path.length >= 3) setLoop(path);
      return;
    }
    if (BOX_KINDS.includes(going.kind)) {
      setDraft((box) => {
        if (box) put(going.kind, marks.withShape(going.shape, box));
        return null;
      });
    }
  }

  // A click with the polygon shape: another corner, or the one that closes it.
  function addCorner(at) {
    const list = live.current.corners || [];
    const zoom = live.current.zoom;
    const near = (q, d) => Math.hypot(q[0] - at.x, q[1] - at.y) * zoom <= d;
    const now = performance.now();
    const doubled = lastCorner.current && now - lastCorner.current < 400 && list.length >= 3 && near(list[list.length - 1], 4);
    lastCorner.current = now;
    if (list.length >= 3 && (near(list[0], 10) || doubled)) {
      closePolygon(list);
      return;
    }
    if (list.some((q) => q[0] === at.x && q[1] === at.y)) return;
    setCorners([...list, [at.x, at.y]]);
    setRubber([at.x, at.y]);
  }

  function closePolygon(list) {
    const size = frameSize();
    const poly = size && marks.polygonFrom(list, size);
    if (!poly || marks.selfIntersects(poly.points)) {
      showBanner("those corners enclose no area or cross each other; click them in order round the outline", true);
      return;
    }
    snapshot();
    put(live.current.settings.anchors.place, poly);
    setCorners(null);
    setRubber(null);
  }

  // A corner dragged: the outline follows unless it would cross itself.
  function moveCorner(going, p) {
    const size = frameSize();
    const here = marks.entryOf(currentMarks(), live.current.active)[going.kind];
    if (!size || !here || !here.points) return;
    const to = clampPair([Math.round(p.x), Math.round(p.y)], size);
    const points = here.points.map((q, i) => (i === going.i ? to : q));
    if (!marks.selfIntersects(points)) put(going.kind, { shape: "polygon", points });
  }

  // The loop, as the polygon the simplify slider asks for.
  const loopShape = () => {
    const size = frameSize();
    const keep = Math.round(marks.MAX_CORNERS - (live.current.settings.anchors.simplify / 100) * (marks.MAX_CORNERS - 3));
    return live.current.loop && size ? marks.polygonFrom(live.current.loop, size, keep, live.current.settings.anchors.convex) : null;
  };
  const acceptLoop = () => {
    const shape = loopShape();
    if (!shape) {
      showBanner("that loop encloses no area; draw it again", true);
      return;
    }
    snapshot();
    put(live.current.settings.anchors.place, shape);
    setLoop(null);
  };

  // Typed numbers, buttons and keys on the marks.
  const anchorActs = {
    set: (kind, value, name = "") => put(kind, value, name),
    clear: (kind, name = "") => {
      snapshot();
      setHeld(marks.clear(currentMarks(), anchorTargets(), kind, name));
    },
    // From the clear menu: one kind of mark (or all) off every frame, or off this frame only.
    clearScope: (scope, here) => {
      const held = currentMarks();
      const a = live.current.active;
      const n = marks.countOf(held, scope, here ? a : null);
      if (!n) return;
      snapshot();
      setHeld(marks.clearKind(held, scope, here ? [a] : undefined));
      showBanner(`removed ${plural(n, "mark")}${here ? ` from frame ${a + 1}` : ""}; ctrl+z brings ${n === 1 ? "it" : "them"} back`);
    },
    // Del takes the mark the tool is set to; Shift+Del every mark on the frame.
    deleteMark: (whole) => {
      const set = live.current.settings.anchors;
      const a = live.current.active;
      const here = marks.entryOf(currentMarks(), a);
      if (whole) return anchorActs.clearScope("all", true);
      const present = set.place === "point" ? (here.points || {})[set.point] : here[set.place];
      if (!present) return;
      anchorActs.clear(set.place, set.point);
    },
    add: (kind) => {
      const size = frameSize();
      const s = surveyed(live.current.active);
      if (!size) return;
      if (kind === "pivot") {
        put("pivot", s ? marks.footPivot(s) : [Math.round(size.width / 2), size.height]);
      } else if (s) {
        const wide = kind === "hitbox" ? Math.max(1, Math.round(s.width / 3)) : s.width;
        put(kind, [kind === "hitbox" ? s.left + s.width : s.left, s.top, wide, s.height]);
      } else {
        put(kind, [Math.round(size.width / 4), Math.round(size.height / 4), Math.round(size.width / 2), Math.round(size.height / 2)]);
      }
    },
    copyPrevious: () => {
      const a = live.current.active;
      if (a > 0) snapshot();
      if (a > 0) setHeld(marks.copyFrom(currentMarks(), a - 1, a));
    },
    pick: (name) => setAnchors({ point: name, place: "point" }),
    // The selected box's outline as its convex hull.
    makeConvex: (kind) => {
      const there = marks.entryOf(currentMarks(), live.current.active)[kind];
      const hull = there && there.points && marks.convexOf(there);
      if (!hull) return;
      snapshot();
      put(kind, hull);
    },
    drop: (name) => {
      snapshot();
      setHeld(marks.removePoint(currentMarks(), name));
    },
    addName: (name) => {
      snapshot();
      setHeld(marks.addPoint(currentMarks(), name));
      setAnchors({ point: name, place: "point" });
    },
  };

  // Arrow keys move the selected mark; false when there is none on this frame, so they step frames.
  function nudge(dx, dy) {
    const set = live.current.settings.anchors;
    const size = frameSize();
    const here = marks.entryOf(currentMarks(), live.current.active);
    const name = pointName();
    const present = set.place === "point" ? (here.points || {})[name] : here[set.place];
    if (!size || !present) return false;
    setHeld(marks.move(currentMarks(), anchorTargets(), set.place, name, dx, dy, size));
    return true;
  }

  // ---- what a tool gets (tools/index.js)

  const ctx = {
    store,
    live,
    frame: () => store.frames.get(live.current.active),
    targetFrames,
    pixelAt,
    colourAt,
    // A tool changed `rect` of `f`: draw it, if `f` is the frame on the canvas.
    drew: (f, rect) => {
      if (f.index === live.current.active) markDirty(rect);
    },
    finishOps,
    capture,
    startPan,
    setSettings,
    showBanner,
    selection: { pick: pickSelection, nudge: (dx, dy) => nudgeSelection(dx, dy), loop: setSelLoop },
    anchors: {
      start: startPlacing,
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
  };
  ctxRef.current = ctx;

  // ---- actions

  // ``patch`` is a change to the panel's knobs that a caller has just set and
  // that React may not have applied yet: compare's "use this".
  // `only` keys those frames instead of this one and the checked (a filmstrip tile's menu).
  async function removeBackground(patch = {}, only = null) {
    const indices = only || targetIndices();
    const knobs = bgKnobs({ ...live.current.settings.bg, ...patch });
    if (onDerive) {
      await derive({ op: "remove-background", knobs, indices });
      return;
    }
    setBusy(true);
    try {
      const changed = [];
      for (const index of indices) {
        const f = await ensureLoaded(folder, index);
        const keyed = await imageDataOf(await api.edit.keyed(index, knobs));
        applyKey(f, keyed, knobs);
        changed.push(f);
      }
      finishOps(changed);
    } catch (error) {
      showBanner(error, true);
    } finally {
      setBusy(false);
    }
  }

  // A new set made from this one by the host; this page is made again on it,
  // so nothing here changes.
  async function derive(body) {
    setBusy(true);
    try {
      await keepWork();
      await onDerive({ ...body, frames: exportStore(store), revision: stage.revision });
    } catch (error) {
      showBanner(error, true);
    } finally {
      setBusy(false);
    }
  }

  const resizeSet = () => derive({ op: "resize", size: resizeKnobs(live.current.settings.resize) });

  // The sizes as a markdown table, for a note or an issue; the page keeps no file of it.
  async function report() {
    if (!survey) return;
    const rows = survey.frames.map(
      (f, i) =>
        `| ${String(i + 1).padStart(3, "0")} | ${f.height} px | ${f.off ? percent(f.drift) : "within " + survey.flag + "%"} |`
    );
    const text = [
      `character height, ${survey.frames.length} frames · median ${survey.median} px · ${survey.min}–${survey.max} px`,
      "",
      "| frame | height | against the median |",
      "| ----- | ------ | ------------------ |",
      ...rows,
    ].join("\n");
    try {
      await navigator.clipboard.writeText(text);
      showBanner(`copied the size report (${rows.length} rows)`);
    } catch (error) {
      showBanner("could not copy the report: " + (error.message || error), true);
    }
  }

  // ---- the selection (select.js)

  // What `pick(frame)` selects, laid onto each target frame's selection: "replace", "add" or "take".
  // The wand, the lasso and the section's rules all come here.
  function pickSelection(pick, how) {
    for (const f of targetFrames()) sel.hold(f, sel.combine(f.selection, pick(f), how));
    bump();
  }

  // The selection section's rule, run on this frame and every checked one; shift on the button adds,
  // alt takes away.
  function selectNow(event) {
    const rule = live.current.settings.select;
    let outline = null;
    pickSelection((f) => {
      const picked = sel.selectBy(f, rule);
      if (f.index === live.current.active) outline = picked.outline;
      return picked.selection;
    }, event ? sel.howOf(event) : "replace");
    store.outline = outline;
  }

  // What is not selected, on the same frames; a frame with nothing selected becomes all selected.
  function invertSelection() {
    for (const f of targetFrames()) {
      sel.hold(f, f.selection ? f.selection.map((v) => 1 - v) : new Uint8Array(f.width * f.height).fill(1));
    }
    bump();
  }

  // No pixel selected on any frame held.
  function dropSelection() {
    store.frames.forEach((f) => sel.hold(f, null));
    bump();
  }

  // The selection moved by whole pixels on the target frames; false when this frame has none.
  function nudgeSelection(dx, dy) {
    if (!selectionHere()) return false;
    for (const f of targetFrames()) {
      if (f.selection) sel.hold(f, sel.shift(f.selection, f.width, f.height, dx, dy));
    }
    bump();
    return true;
  }

  // One action on the selected pixels of every target frame that has some, as one history step each.
  function onSelection(kind) {
    const s = live.current.settings;
    const rgb = hexToRgb(s.colour);
    const shade = s.select.shade / 100;
    const changed = [];
    for (const f of targetFrames()) {
      const rect = f.selection && sel.rectOf(f.selection, f.width);
      if (!rect) continue;
      const before = { mask: f.mask.slice(), paint: f.paint.slice() };
      if (kind === "erase") sel.eraseSelected(f, f.selection);
      else if (kind === "fill") sel.fillSelected(f, f.selection, rgb);
      else if (kind === "recolour") sel.recolourSelected(f, f.selection, rgb);
      else sel.shadeSelected(f, f.selection, kind === "darker" ? -shade : shade);
      recordPixels(f, `${kind} selection`, rect, before);
      changed.push(f);
    }
    finishOps(changed);
  }

  function reset() {
    if (!frame) return;
    resetFrame(frame);
    finishOps([frame]);
  }

  // The selected tool's own history goes first (the anchors' marks), then the frame's.
  function step(dir) {
    const own = toolById(live.current.settings.tool).history;
    if (own && own.step(ctxRef.current, dir)) return;
    const f = store.frames.get(live.current.active);
    if (!(dir < 0 ? canUndo(f) : canRedo(f))) return;
    jumpTo(f, f.cursor + dir);
    finishOps([f]);
  }
  const undo = () => step(-1);
  const redo = () => step(1);

  // ---- the right-click menus (menus.js)

  const menuActs = {
    useColour: (colour) => setSettings({ colour }),
    keyOut: (colour) => {
      const patch = { mode: "colour", colour };
      setBg(patch);
      removeBackground(patch);
    },
    selectColour: (px, contiguous) =>
      pickSelection((f) => sel.wandSelection(f, px.x, px.y, live.current.settings.tolerance, contiguous), "replace"),
    selectSprite: () => pickSelection((f) => sel.opaqueSelection(f), "replace"),
    selectEdge: () => pickSelection((f) => sel.selectBy(f, { ...live.current.settings.select, mode: "band", width: 1 }).selection, "replace"),
    onSelection,
    invert: invertSelection,
    deselect: dropSelection,
    undo,
    redo,
    actualSize: () => actualSize(store.frames.get(live.current.active)),
    fit: () => fit(store.frames.get(live.current.active)),
    toggleGrid: () => setSettings({ pixelGrid: !live.current.settings.pixelGrid }),
    // The filmstrip's
    toggleChecked: (index) => toggleChecked(index),
    checkFrom: (index) => setChecked((was) => new Set([...was, ...live.current.frames.map((f) => f.index).filter((i) => i >= index)])),
    checkAll,
    copyAnchors: (from, to) => {
      snapshot();
      setHeld(marks.copyFrom(currentMarks(), from, to));
    },
    clearAnchors: (index) => {
      snapshot();
      setHeld(marks.clearKind(currentMarks(), "all", [index]));
    },
    removeOn: (index) => removeBackground({}, [index]),
    resetOn: (index) => {
      const f = store.frames.get(index);
      if (!f) return;
      resetFrame(f);
      finishOps([f]);
    },
    copyPng: (index) => copyPng(index),
    // A mark's
    copyMark: ({ kind, name, value }, indices) => {
      const a = live.current.active;
      snapshot();
      setHeld(marks.place(currentMarks(), (indices || frameIndices()).filter((i) => i !== a), kind, value, name));
    },
    setMark: ({ kind, name }, value) => {
      snapshot();
      setHeld(marks.place(currentMarks(), [live.current.active], kind, value, name));
    },
    convex: (kind) => anchorActs.makeConvex(kind),
    deleteMark: ({ kind, name }) => {
      snapshot();
      setHeld(marks.clear(currentMarks(), [live.current.active], kind, name));
    },
  };

  // A right click on the frame: the menu of the mark under it while the marks show, else the frame's.
  function openFrameMenu(right) {
    const at = { x: right.x, y: right.y };
    const { settings: s, active: a } = live.current;
    if (right.p && (effectiveTool() === "anchors" || s.section === "anchors")) {
      const mark = markAt(marks.entryOf(currentMarks(), a), right.p, live.current.zoom);
      if (mark) {
        setAnchors(mark.kind === "point" ? { place: "point", point: mark.name } : { place: mark.kind });
        setMenu({ on: "mark", at, mark });
        return;
      }
    }
    setMenu({ on: "canvas", at, px: right.p ? colourAt(right.p) : null });
  }

  // A frame as it shows, on the clipboard as a PNG; the server's copy of one not opened yet.
  async function copyPng(index) {
    try {
      const f = store.frames.get(index);
      let blob;
      if (f) {
        const c = document.createElement("canvas");
        c.width = f.width;
        c.height = f.height;
        const g = c.getContext("2d");
        const out = g.createImageData(f.width, f.height);
        composite(f, out, fullRect(f));
        g.putImageData(out, 0, 0);
        blob = await new Promise((done) => c.toBlob(done, "image/png"));
      } else {
        blob = await (await fetch(api.edit.sourceUrl(index, null, store.revision))).blob();
      }
      await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
      showBanner(`copied frame ${index + 1} as a PNG`);
    } catch (error) {
      showBanner("could not copy the frame: " + (error.message || error), true);
    }
  }

  function menuProps(m) {
    const a = live.current.active;
    if (m.on === "tile") {
      const held = currentMarks();
      return tileMenu({
        index: m.index, count: frames.length, checked: checked.has(m.index),
        carries: !!held.frames[m.index], hasPrevious: !!held.frames[m.index - 1],
        touched: touched(store.frames.get(m.index)), busy,
      }, menuActs);
    }
    if (m.on === "mark") {
      const s = surveyed(a);
      return markMenu({
        mark: m.mark, index: a, count: frames.length,
        checkedOthers: [...checked].filter((i) => i !== a).sort((x, y) => x - y),
        foot: s ? s.foot + 1 : null,
      }, menuActs);
    }
    const f = store.frames.get(a);
    const s = live.current.settings;
    return canvasMenu({
      px: m.px, selected: !!(f && f.selection), keyed: s.bg.method !== "checker" && s.bg.method !== "outline",
      colour: s.colour, canUndo: canUndo(f) || (!!chosenTool.history && chosenTool.history.can(ctx, -1)),
      canRedo: canRedo(f) || (!!chosenTool.history && chosenTool.history.can(ctx, 1)), grid: s.pixelGrid, hasFrame: !!f,
    }, menuActs);
  }

  function jumpHistory(cursor) {
    if (!frame) return;
    jumpTo(frame, cursor);
    finishOps([frame]);
  }

  function stepFrame(delta) {
    const n = live.current.frames.length;
    if (!n) return;
    setActive((a) => (a + delta + n) % n);
  }

  async function save() {
    setBusy(true);
    try {
      await keepWork();
      const size = onDerive ? null : resizeKnobs(live.current.settings.resize);
      const withMarks = !marks.isEmpty(held) || store.anchored;
      const anchorBody = withMarks ? marks.toServer(held, survey, live.current.settings.anchors.follow) : null;
      const data = await api.edit.save(exportStore(store), size, stage.revision, anchorBody);
      store.anchored = !marks.isEmpty(held);
      const sized = data.resize ? `, at ${data.resize.to[0]}×${data.resize.to[1]} (${data.resize.resample_used})` : "";
      showBanner(
        `written to ${data.output} (${data.written} images, ${data.keyed} keyed, ` +
          `${data.edited} edited by hand, ${pct(data.cleared)} cleared${sized})` +
          (data.resize && data.resize.note ? `. ${data.resize.note}` : "")
      );
      store.saved = true;
      setSaved(true);
      if (onSaved) onSaved();
      return true;
    } catch (error) {
      showBanner(error, true);
      return false;
    } finally {
      setBusy(false);
    }
  }

  // One button, two presses: the first saves and says what was written,
  // the second moves on -- a re-save would only be refused anyway.
  async function saveAndContinue() {
    if (saved) {
      if (onContinue) onContinue();
    } else {
      await save();
    }
  }

  // ---- keys

  const selectionHere = () => {
    const f = store.frames.get(live.current.active);
    return !!(f && f.selection);
  };

  const tookKey = (event, key) => {
    const own = toolById(live.current.settings.tool).onKey;
    return !!own && own(ctxRef.current, event, key);
  };

  // The page's keys are one layer (keys.js): a dialog over the page, or the viewer, takes them
  // first; a key typed into a field is the field's.
  useKeys((event, key) => {
    const ctrl = event.ctrlKey || event.metaKey;
    if (ctrl && key === "z") {
      event.preventDefault();
      event.shiftKey ? redo() : undo();
    } else if (ctrl && key === "y") {
      event.preventDefault();
      redo();
    } else if (ctrl && key === "a") {
      event.preventDefault();
      checkAll();
    } else if (key === "escape" && sampler.current) {
      sampler.current.cancel();
      sample(null);
    } else if (key === "escape" && live.current.comparing) {
      setComparing(false);
    } else if (key === " ") {
      event.preventDefault();
      setSpaceHeld(true);
    } else if (key === "alt") {
      event.preventDefault();
      setAltHeld(true);
    } else if (tookKey(event, key)) {
      // the selected tool's own key
    } else if ((key === "delete" || key === "backspace") && selectionHere()) {
      event.preventDefault();
      onSelection("erase");
    } else if ((key === "escape" || (ctrl && key === "d")) && selectionHere()) {
      event.preventDefault();
      dropSelection();
    } else if (ctrl && event.shiftKey && key === "i") {
      event.preventDefault();
      invertSelection();
    } else if (key === "[" || key === "]") {
      const s = live.current.settings;
      const step = key === "[" ? -Math.max(1, Math.round(s.size / 10)) : Math.max(1, Math.round(s.size / 10));
      setSettings({ size: Math.max(1, Math.min(200, s.size + step)) });
    } else if (key === "+" || key === "=") {
      zoomBy(1.5);
    } else if (key === "-") {
      zoomBy(1 / 1.5);
    } else if (key === "0") {
      fit(store.frames.get(live.current.active));
    } else if (key === "1") {
      actualSize(store.frames.get(live.current.active));
    } else if (key === "#") {
      setSettings({ pixelGrid: !live.current.settings.pixelGrid });
    } else if (key === "arrowleft") {
      stepFrame(-1);
    } else if (key === "arrowright") {
      stepFrame(1);
    } else {
      const picked = TOOLS.find((t) => t.key === key);
      if (picked && !ctrl) setSettings({ tool: picked.id });
      else return false;
    }
    return true;
  }, {
    onUp: (event, key) => {
      if (key === " ") setSpaceHeld(false);
      if (key === "alt") setAltHeld(false);
    },
  });

  // ---- derived

  const current = effectiveTool();
  const currentTool = toolById(current);
  const shades = currentTool.id === "picker" && hover && display.current
    ? nearbyShades(display.current, hover.x, hover.y, settings.pickerWindow, settings.pickerClose)
    : null;
  const chosenTool = toolById(settings.tool);
  const keyedCount = [...store.frames.values()].filter((f) => f.key).length;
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

  return html`<div class="edit-page">
    <${OptionsBar}
      tool=${currentTool}
      settings=${settings}
      setSettings=${setSettings}
      canUndo=${canUndo(frame) || (!!chosenTool.history && chosenTool.history.can(ctx, -1))}
      canRedo=${canRedo(frame) || (!!chosenTool.history && chosenTool.history.can(ctx, 1))}
      onUndo=${undo}
      onRedo=${redo}
      checkedCount=${checked.size}
      palette=${framePalette}
      sample=${sample}
      shades=${shades}
    />

    <div class="edit-body">
      <${ToolRail} current=${current} onPick=${(id) => setSettings({ tool: id })} />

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
          class="frame-wrap"
          style=${`left:${pan.x}px;top:${pan.y}px;width:${frame.width * zoom}px;height:${frame.height * zoom}px`}
        >
          <canvas class="pixels" ref=${canvas}></canvas>
          ${(frame.selection || selLoop) &&
            html`<${sel.SelectionAnts} path=${frame.selectionPath} loop=${selLoop} zoom=${zoom} />`}
          ${settings.pixelGrid && zoom >= GRID_ZOOM &&
            html`<div class="pixel-grid" style=${`background-size:${zoom}px ${zoom}px`}></div>`}
          ${settings.guides && survey && survey.frames[active] &&
            html`<${SizeGuides} survey=${survey} index=${active} zoom=${zoom} />`}
          ${(current === "anchors" || settings.section === "anchors") &&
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
                       onClick=${() => setSettings({ section: "size" })}>→ ${resizeInfo.to[0]}×${resizeInfo.to[1]}</button>`}
          ${batch && html`<span class="hud-chip batch">batch · ${batchCount} frames</span>`}
          ${frame && frame.selection &&
          html`<span class="hud-chip selected" onPointerDown=${(event) => event.stopPropagation()}>
            <button type="button" title="pixels selected on this frame; click for the selection section"
                    onClick=${() => setSettings({ section: "selection" })}>${frame.selectionCount} px selected</button>
            <button type="button" class="deselect" title="deselect (ctrl+d)" aria-label="deselect" onClick=${dropSelection}>✕</button>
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
          <button class="fit" title="real size (1)" onClick=${() => actualSize(frame)}>1:1</button>
          <button class="fit" title="fit (0)" onClick=${() => fit(frame)}>fit</button>
          <span class="vsep"></span>
          <button class=${"gridtoggle" + (settings.pixelGrid ? " on" : "")} title="pixel grid, from 8× (#)" aria-pressed=${settings.pixelGrid}
                  onClick=${() => setSettings({ pixelGrid: !settings.pixelGrid })}>#</button>
        <//>
        <div class="hud bottom-left hud-hint">${currentTool.hint}${frame && frame.selection && !/ctrl\+d/.test(currentTool.hint) ? " · inside the selection · ctrl+d deselects" : ""}</div>
        ${!frame && html`<div class="hud centre hud-hint">loading frame…</div>`}
        ${sizeToggle}
      </div>`}

      <${EditPanel}
        section=${settings.section}
        onSection=${(section) => setSettings({ section })}
        parts=${{
          background: {
            bg: settings.bg, setBg, busy, hasFrame: !!frame, target, previewMask, derives: !!onDerive,
            palette: framePalette, sample,
            onTogglePreview: () => setPreviewMask((p) => !p),
            comparing, onToggleCompare: () => setComparing((c) => !c),
            onRemove: () => removeBackground(),
            more: settings.moreKnobs, onToggleMore: () => setSettings({ moreKnobs: !settings.moreKnobs }),
          },
          selection: {
            select: settings.select, setSelect, count: frame ? frame.selectionCount || 0 : 0,
            outline: store.outline || null, target, hasFrame: !!frame,
            colour: settings.colour, setColour: (colour) => setSettings({ colour }), palette: framePalette, sample,
            onSelect: selectNow, onInvert: invertSelection, onNone: dropSelection, onAct: onSelection,
          },
          size: {
            resize: settings.resize, setResize, info: resizeReady ? resizeInfo : null, frameCount: frames.length,
            derives: !!onDerive, ready: resizeReady, busy, onResize: resizeSet,
          },
          anchors: {
            held, active, size: frame ? { width: frame.width, height: frame.height } : null, anchors: settings.anchors,
            setAnchors, act: anchorActs, frameCount: frames.length, MenuButton,
          },
          frames: { keyedCount, frameCount: frames.length, batchCount, onSelectAll: checkAll, onClear: () => setChecked(new Set()) },
          history: { frame, onJump: jumpHistory },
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
    ${menu && html`<${ContextMenu} at=${menu.at} ...${menuProps(menu)} onClose=${() => setMenu(null)}
      onPick=${(id) => { const item = menuProps(menu).items.find((x) => x.id === id); if (item) item.run(); }} />`}
  </div>`;
}

// The lines drawn over the frame: the set's median height and the row the feet stand on, this
// frame's character box, and its height. The wrap is the frame, so a row is a top in px.
function SizeGuides({ survey, index, zoom }) {
  const f = survey.frames[index];
  if (!f.height) return null;
  const feet = survey.line != null ? survey.line : Math.max(...survey.frames.filter((x) => x.height).map((x) => x.foot + 1));
  const medianTop = feet - survey.median;
  return html`<div class="size-guides">
    <div class="guide" style=${`top:${medianTop * zoom}px`}></div>
    <span class="size-chip guide-chip" style=${`top:${medianTop * zoom}px;right:6px`}>set median ${survey.median} px</span>
    <div class="guide foot" style=${`top:${feet * zoom}px`}></div>
    <span class="size-chip ok guide-chip" style=${`top:${feet * zoom + 12}px;left:6px`}>foot line · y ${feet}</span>
    <div class=${"guide-box" + (f.off ? " off" : "")}
         style=${`left:${f.left * zoom}px;top:${f.top * zoom}px;width:${f.width * zoom}px;height:${f.height * zoom}px`}></div>
    <span class=${"size-chip guide-chip" + (f.off ? " warn" : "")}
          style=${`left:${f.left * zoom}px;top:${f.top * zoom - 14}px`}>${f.height} px${f.off ? ` · ${percent(f.drift)}` : ""}</span>
  </div>`;
}
