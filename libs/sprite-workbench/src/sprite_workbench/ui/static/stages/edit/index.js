"use strict";

// The edit stage: a workspace from docs/spec/new_partial_design.html. A tool rail
// (hand, restore brush, eraser, colour brush, magic eraser), an options bar
// that follows the tool, the frame on a checkerboard at its own pixels,
// a properties panel where background removal is an explicit action -- on
// this frame or on a checked batch -- with the frame's history beside it,
// and a filmstrip of every frame underneath.
//
// This module is the workspace's state and its pointer and keyboard work:
// zoom and pan, strokes as they happen, the batch. The frames themselves
// and their history live in store.js, the arithmetic in pixels.js and
// tools.js, and the bars, panel and filmstrip are props-only components
// beside this file. Save sends, per touched frame, the key's knobs and the
// two layers as PNGs; the server keys the frame again with the same
// library call and bakes the layers in.
//
// A host that keeps frame sets passes `onDerive(body)`: "remove background"
// and "resize" then leave these frames alone and hand it the hand work with
// the key or the size, for a new set made from this one. Without it the key
// lands here, undoably, and the size is applied when the frames are saved.

import { useEffect, useLayoutEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../html.js";
import { Check, OptionSlider } from "../../components.js";
import { SizeStrip } from "./sizestrip.js";
import * as api from "../../api.js";
import { useBanner } from "../../banner.js";
import { remember, remembered } from "../../hooks.js";
import { percent } from "../../sizes.js";
import { composite, fullRect, imageDataOf, thumbOf, unionRect } from "./pixels.js";
import * as marks from "./anchors.js";
import { BRUSH_LIKE, PIXEL_LIKE, TOOLS, brushFor, dab, line, pencilFor, stamp, toolById, wand } from "./tools.js";
import {
  SETTINGS,
  applyKey,
  bgKnobs,
  canRedo,
  canUndo,
  ensureLoaded,
  exportStore,
  jumpTo,
  normaliseKnobs,
  recallSettings,
  recordPixels,
  recordStroke,
  recordWand,
  rememberSettings,
  resetFrame,
  resizeKnobs,
  storeFor,
  touched,
} from "./store.js";
import { OptionsBar, ToolRail } from "./toolbars.js";
import { EditPanel } from "./panel.js";
import { Filmstrip } from "./filmstrip.js";
import { CompareView, VARIANTS } from "./compare.js";
import { ResizedView } from "./resized.js";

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
    <${OptionSlider} label="simplify" min="0" max="100" value=${simplify}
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
    return { ...now, bg: { ...now.bg }, resize: { ...now.resize }, character: { ...now.character }, anchors: { ...now.anchors } };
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
  const vertexDrag = useRef(null);
  const lastCorner = useRef(null);
  const [spaceHeld, setSpaceHeld] = useState(false);
  const [altHeld, setAltHeld] = useState(false);
  const [hovering, setHovering] = useState(false);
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
  const stroke = useRef(null);
  const placing = useRef(null);
  const drag = useRef(null);
  const fitted = useRef(null);
  // Fresh values for the keyboard and pointer handlers, which are bound once.
  const live = useRef({});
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
      };
      Object.assign(SETTINGS, next);
      rememberSettings(next);
      return next;
    });
  };
  const setBg = (patch) => setSettings({ bg: patch });
  const setCharacter = (patch) => setSettings({ character: patch });
  const setAnchors = (patch) => setSettings({ anchors: patch });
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
  const effectiveTool = () => {
    const { settings: s, spaceHeld: space, altHeld: alt } = live.current;
    if (space) return "hand";
    if (alt && s.tool === "eraser") return "restore";
    if (alt && s.tool === "pencil") return "picker";
    return s.tool;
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
    composite(frame, display.current, fullRect(frame), previewMask);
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
  const characterKey = JSON.stringify(normaliseKnobs(settings.character, {}, standing));
  useEffect(() => {
    if (!frames.length || !measure) return undefined;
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
  }, [characterKey, frames.length, tick, measure]);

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
    composite(f, display.current, rect, live.current.previewMask);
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

  const pressureOf = (event) =>
    live.current.settings.pressure && event.pointerType === "pen" && event.pressure > 0
      ? event.pressure
      : 1;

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

  // After an op landed on some frames: new thumbs, a fresh full draw. What was
  // saved no longer says what is on the canvas, so the button saves again.
  const finishOps = (touchedFrames) => {
    if (store.saved) {
      store.saved = false;
      setSaved(false);
    }
    touchedFrames.forEach((f) => {
      f.version++;
      f.thumb = thumbOf(f);
    });
    if (raf.current) {
      cancelAnimationFrame(raf.current);
      raf.current = 0;
      dirty.current = null;
    }
    bump();
  };

  function stampAll(p, pressure) {
    const s = stroke.current;
    const set = live.current.settings;
    const radius = Math.max(0.5, set.size / 2);
    const hardness = set.hardness / 100;
    const strength = (set.opacity / 100) * pressure;
    const cx = Math.floor(p.x) + 0.5;
    const cy = Math.floor(p.y) + 0.5;
    const from = s.last || { x: cx, y: cy };
    const dist = Math.hypot(cx - from.x, cy - from.y);
    const steps = s.last ? Math.max(1, Math.ceil(dist / Math.max(0.5, radius / 2))) : 0;
    for (let k = 0; k <= steps; k++) {
      const t = steps ? k / steps : 1;
      const x = from.x + (cx - from.x) * t;
      const y = from.y + (cy - from.y) * t;
      for (const target of s.targets) {
        const rect = stamp(target.frame, x, y, radius, hardness, strength, target.apply);
        if (rect) {
          target.rect = unionRect(target.rect, rect);
          if (target.frame.index === live.current.active) markDirty(rect);
        }
      }
    }
    s.last = { x: cx, y: cy };
  }

  function endStroke() {
    const s = stroke.current;
    if (!s) return;
    stroke.current = null;
    const changed = [];
    for (const target of s.targets) {
      if (!target.rect) continue;
      if (s.layer === "pixels") recordPixels(target.frame, s.erase ? "pencil erase" : "pencil", target.rect, target.before);
      else recordStroke(target.frame, s.tool, s.layer, target.rect, target.before);
      changed.push(target.frame);
    }
    finishOps(changed);
  }

  // A pencil stroke: whole pixels, joined by a straight line between the pointer's samples.
  function startPencil(event, erase) {
    const colour = live.current.settings.colour;
    stroke.current = {
      tool: "pencil",
      layer: "pixels",
      erase,
      size: live.current.settings.pixelSize,
      last: null,
      targets: targetFrames().map((f) => ({
        frame: f,
        before: { mask: f.mask.slice(), paint: f.paint.slice() },
        rect: null,
        apply: pencilFor(f, colour, erase),
      })),
    };
    viewport.current.setPointerCapture(event.pointerId);
    drawPencil(pixelAt(event));
  }

  function drawPencil(p) {
    const s = stroke.current;
    const here = { x: Math.floor(p.x), y: Math.floor(p.y) };
    line(s.last || here, here, (x, y) => {
      for (const target of s.targets) {
        const rect = dab(target.frame, x, y, s.size, target.apply);
        if (!rect) continue;
        target.rect = unionRect(target.rect, rect);
        if (target.frame.index === live.current.active) markDirty(rect);
      }
    });
    s.last = here;
  }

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
    readoutSwatch.current.style.background = at.alpha ? at.hex : "transparent";
    readoutText.current.textContent = `x ${at.x} · y ${at.y} · ${at.alpha ? at.hex.slice(1) : "clear"}`;
  }

  const startPan = (event) => {
    drag.current = { pointerId: event.pointerId, from: viewportPoint(event), pan: live.current.pan };
    viewport.current.setPointerCapture(event.pointerId);
  };

  const onPointerDown = (event) => {
    // The middle button pans under any tool, as in Figma.
    if (event.button === 1) {
      event.preventDefault();
      startPan(event);
      return;
    }
    const which = effectiveTool();
    // The right button erases, with the pencil.
    if (event.button === 2 && which === "pencil" && store.frames.get(live.current.active)) {
      startPencil(event, true);
      return;
    }
    if (event.button !== 0) return;
    if (which === "hand") {
      startPan(event);
      return;
    }
    if (!store.frames.get(live.current.active)) return;
    const p = pixelAt(event);
    if (which === "pencil") {
      startPencil(event, live.current.settings.pencilMode === "erase");
      return;
    }
    if (which === "picker") {
      const at = colourAt(p);
      if (at && at.alpha) setSettings({ colour: at.hex });
      return;
    }
    if (which === "anchors") {
      startPlacing(event, p);
      return;
    }
    if (which === "wand") {
      const f0 = store.frames.get(live.current.active);
      const px = Math.floor(p.x);
      const py = Math.floor(p.y);
      if (px < 0 || py < 0 || px >= f0.width || py >= f0.height) return;
      const changed = [];
      for (const f of targetFrames()) {
        const before = f.mask.slice();
        const rect = wand(f, px, py, live.current.settings.tolerance, live.current.settings.contiguous);
        if (!rect) continue;
        recordWand(f, rect, before);
        changed.push(f);
      }
      finishOps(changed);
      return;
    }
    const layer = which === "colour" ? "paint" : "mask";
    stroke.current = {
      tool: which,
      layer,
      last: null,
      targets: targetFrames().map((f) => ({
        frame: f,
        before: f[layer].slice(),
        rect: null,
        apply: brushFor(f, which, live.current.settings.colour),
      })),
    };
    viewport.current.setPointerCapture(event.pointerId);
    stampAll(p, pressureOf(event));
  };

  const onPointerMove = (event) => {
    readPixel(event);
    if (cursorEl.current) {
      const p = viewportPoint(event);
      const now = live.current;
      if (PIXEL_LIKE.has(effectiveTool())) {
        // The square follows the pixel the pointer is on, not the pointer.
        if (canvas.current && store.frames.get(now.active)) {
          const size = effectiveTool() === "pencil" ? now.settings.pixelSize : 1;
          const at = pixelAt(event);
          const reach = (size - 1) >> 1;
          cursorEl.current.style.left = now.pan.x + (Math.floor(at.x) - reach) * now.zoom + "px";
          cursorEl.current.style.top = now.pan.y + (Math.floor(at.y) - reach) * now.zoom + "px";
        }
      } else {
        cursorEl.current.style.left = p.x + "px";
        cursorEl.current.style.top = p.y + "px";
      }
    }
    if (vertexDrag.current) {
      moveCorner(pixelAt(event));
      return;
    }
    if (placing.current) {
      keepPlacing(pixelAt(event));
      return;
    }
    if (live.current.corners && live.current.settings.tool === "anchors") {
      const p = pixelAt(event);
      setRubber([Math.round(p.x), Math.round(p.y)]);
    }
    if (drag.current) {
      const p = viewportPoint(event);
      setPan({
        x: drag.current.pan.x + (p.x - drag.current.from.x),
        y: drag.current.pan.y + (p.y - drag.current.from.y),
      });
      return;
    }
    if (!stroke.current) return;
    const samples = event.getCoalescedEvents ? event.getCoalescedEvents() : [event];
    for (const sample of samples.length ? samples : [event]) {
      if (stroke.current.layer === "pixels") drawPencil(pixelAt(sample));
      else stampAll(pixelAt(sample), pressureOf(sample));
    }
  };

  const onPointerUp = () => {
    drag.current = null;
    vertexDrag.current = null;
    endPlacing();
    endStroke();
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
  const marksUndoable = () => live.current.settings.tool === "anchors";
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

  function startPlacing(event, p) {
    const set = live.current.settings.anchors;
    const size = frameSize();
    const at = { x: Math.round(p.x), y: Math.round(p.y) };
    if (set.place === "point" && !pointName()) {
      setSettings({ section: "anchors" });
      showBanner("name a point in the anchors section first (hand, head, muzzle ...)", true);
      return;
    }
    const kind = set.place;
    if (BOX_KINDS.includes(kind)) {
      // A polygon already there gives up a corner to a drag.
      const there = marks.entryOf(currentMarks(), live.current.active)[kind];
      const i = there && there.points && !live.current.corners ? cornerNear(there.points, p) : -1;
      if (i >= 0) {
        snapshot();
        vertexDrag.current = { kind, i };
        viewport.current.setPointerCapture(event.pointerId);
        return;
      }
      if (set.shape === "polygon") {
        addCorner(at);
        return;
      }
      if (set.shape === "freehand") {
        lassoPts.current = [[p.x, p.y]];
        setLoop(null);
        setLasso([[p.x, p.y]]);
        placing.current = { kind, freehand: true };
        viewport.current.setPointerCapture(event.pointerId);
        return;
      }
    }
    snapshot();
    placing.current = { kind, start: at, name: kind === "point" ? pointName() : "", shape: set.shape };
    viewport.current.setPointerCapture(event.pointerId);
    if (BOX_KINDS.includes(kind)) setDraft(marks.boxBetween(at, at, size));
    else put(kind, [at.x, at.y], placing.current.name);
  }

  function keepPlacing(p) {
    const going = placing.current;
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

  function endPlacing() {
    const going = placing.current;
    if (!going) return;
    placing.current = null;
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
  function moveCorner(p) {
    const going = vertexDrag.current;
    const size = frameSize();
    const here = marks.entryOf(currentMarks(), live.current.active)[going.kind];
    if (!going || !size || !here || !here.points) return;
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
      showBanner(`removed ${n} mark${n === 1 ? "" : "s"}${here ? ` from frame ${a + 1}` : ""}; ctrl+z brings ${n === 1 ? "it" : "them"} back`);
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

  // ---- actions

  // ``patch`` is a change to the panel's knobs that a caller has just set and
  // that React may not have applied yet: compare's "use this".
  async function removeBackground(patch = {}) {
    const indices = targetIndices();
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

  function reset() {
    if (!frame) return;
    resetFrame(frame);
    finishOps([frame]);
  }

  function undo() {
    if (marksUndoable() && stepMarks("anchorHistory", "anchorRedo")) return;
    const f = store.frames.get(live.current.active);
    if (!canUndo(f)) return;
    jumpTo(f, f.cursor - 1);
    finishOps([f]);
  }

  function redo() {
    if (marksUndoable() && stepMarks("anchorRedo", "anchorHistory")) return;
    const f = store.frames.get(live.current.active);
    if (!canRedo(f)) return;
    jumpTo(f, f.cursor + 1);
    finishOps([f]);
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

  useEffect(() => {
    const inField = (event) => event.target.closest("input, select, textarea");
    const down = (event) => {
      if (inField(event)) return;
      const key = event.key.toLowerCase();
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
      } else if (key === "escape" && live.current.comparing) {
        setComparing(false);
      } else if (key === " ") {
        event.preventDefault();
        setSpaceHeld(true);
      } else if (key === "alt") {
        event.preventDefault();
        setAltHeld(true);
      } else if (live.current.settings.tool === "anchors" && key === "escape" && (live.current.corners || live.current.loop)) {
        setCorners(null);
        setRubber(null);
        setLoop(null);
      } else if (live.current.settings.tool === "anchors" && key === "enter" && live.current.corners) {
        event.preventDefault();
        closePolygon(live.current.corners);
      } else if (live.current.settings.tool === "anchors" && key === "enter" && live.current.loop) {
        event.preventDefault();
        acceptLoop();
      } else if (live.current.settings.tool === "anchors" && key === "backspace" && live.current.corners) {
        event.preventDefault();
        const rest = live.current.corners.slice(0, -1);
        setCorners(rest.length ? rest : null);
      } else if (live.current.settings.tool === "anchors" && key === "delete") {
        event.preventDefault();
        anchorActs.deleteMark(event.shiftKey);
      } else if (ctrl && key === "d" && live.current.settings.tool === "anchors") {
        event.preventDefault();
        anchorActs.copyPrevious();
      } else if (
        live.current.settings.tool === "anchors" &&
        ["arrowleft", "arrowright", "arrowup", "arrowdown"].includes(key) &&
        nudge(
          ({ arrowleft: -1, arrowright: 1 }[key] || 0) * (event.shiftKey ? 8 : 1),
          ({ arrowup: -1, arrowdown: 1 }[key] || 0) * (event.shiftKey ? 8 : 1)
        )
      ) {
        event.preventDefault();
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
      }
    };
    const up = (event) => {
      const key = event.key.toLowerCase();
      if (key === " ") setSpaceHeld(false);
      if (key === "alt") setAltHeld(false);
    };
    document.addEventListener("keydown", down);
    document.addEventListener("keyup", up);
    return () => {
      document.removeEventListener("keydown", down);
      document.removeEventListener("keyup", up);
    };
  }, []);

  // ---- derived

  const current = effectiveTool();
  const currentTool = toolById(current);
  const brushLike = BRUSH_LIKE.has(current);
  const keyedCount = [...store.frames.values()].filter((f) => f.key).length;
  const batch = checked.size > 1 || (checked.size === 1 && !checked.has(active));
  const batchCount = targetIndices().length;
  const target = batchCount > 1 ? `${batchCount} frames` : "this frame";
  const pixelLike = PIXEL_LIKE.has(current);
  // A brush's circle is its size at the zoom; the pencil's and picker's square is the pixels it covers.
  const cursorSide = pixelLike ? (current === "pencil" ? settings.pixelSize : 1) * zoom : Math.max(4, settings.size * zoom);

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
    html`<div class="hud bottom-centre size-toggle" role="group" aria-label="show the frame at"
              onPointerDown=${(event) => event.stopPropagation()}>
      ${[["saved", "saved size"], ["source", "source"]].map(
        ([view, label]) => html`<button key=${view} type="button" class=${sizeView === view ? "on" : ""}
                                       aria-pressed=${sizeView === view} onClick=${() => setSizeView(view)}>${label}</button>`
      )}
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
      canUndo=${canUndo(frame) || (settings.tool === "anchors" && !!(store.anchorHistory || []).length)}
      canRedo=${canRedo(frame) || (settings.tool === "anchors" && !!(store.anchorRedo || []).length)}
      onUndo=${undo}
      onRedo=${redo}
      checkedCount=${checked.size}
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
        class=${"edit-viewport" + (current === "hand" ? " hand" : "") + (current === "anchors" ? " anchoring" : "")}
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
        ${(brushLike || pixelLike) &&
        html`<div class=${"brush-cursor" + (pixelLike ? " pixel" : "")} ref=${cursorEl}
             style=${`width:${cursorSide}px;height:${cursorSide}px;display:${hovering ? "block" : "none"}`}></div>`}
        ${loop &&
        html`<${LoopPopover} count=${loop.length} corners=${(loopShape() || { points: [] }).points.length}
          simplify=${settings.anchors.simplify} onSimplify=${(simplify) => setAnchors({ simplify })}
          convex=${settings.anchors.convex} onConvex=${(convex) => setAnchors({ convex })}
          onAgain=${() => setLoop(null)} onAccept=${acceptLoop} />`}
        <div class="hud top-left">
          <span class="hud-chip">frame ${active + 1}/${frames.length}</span>
          ${frame && html`<span class="hud-chip">${frame.width}×${frame.height}</span>`}
          ${resizeReady && resizeInfo &&
          html`<button type="button" class="hud-chip saved-size" title="the size every frame is saved at"
                       onPointerDown=${(event) => event.stopPropagation()}
                       onClick=${() => setSettings({ section: "size" })}>→ ${resizeInfo.to[0]}×${resizeInfo.to[1]}</button>`}
          ${batch && html`<span class="hud-chip batch">batch · ${batchCount} frames</span>`}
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
        <div class="hud bottom-right zoom-box" onPointerDown=${(event) => event.stopPropagation()}>
          <button title="zoom out (-)" onClick=${() => zoomBy(1 / 1.5)}>−</button>
          <span class="zoom-label">${Math.round(zoom * 100)}%</span>
          <button title="zoom in (+)" onClick=${() => zoomBy(1.5)}>+</button>
          <span class="vsep"></span>
          <button class="fit" title="real size (1)" onClick=${() => actualSize(frame)}>1:1</button>
          <button class="fit" title="fit (0)" onClick=${() => fit(frame)}>fit</button>
          <span class="vsep"></span>
          <button class=${"gridtoggle" + (settings.pixelGrid ? " on" : "")} title="pixel grid, from 8× (#)" aria-pressed=${settings.pixelGrid}
                  onClick=${() => setSettings({ pixelGrid: !settings.pixelGrid })}>#</button>
        </div>
        <div class="hud bottom-left hud-hint">${currentTool.hint}</div>
        ${!frame && html`<div class="hud centre hud-hint">loading frame…</div>`}
        ${sizeToggle}
      </div>`}

      <${EditPanel}
        frame=${frame}
        bg=${settings.bg}
        setBg=${setBg}
        busy=${busy}
        target=${target}
        previewMask=${previewMask}
        onTogglePreview=${() => setPreviewMask((p) => !p)}
        comparing=${comparing}
        onToggleCompare=${() => setComparing((c) => !c)}
        onRemoveBackground=${() => removeBackground()}
        keyedCount=${keyedCount}
        frameCount=${frames.length}
        batchCount=${batchCount}
        onSelectAll=${checkAll}
        onClearChecked=${() => setChecked(new Set())}
        onJump=${jumpHistory}
        canReset=${touched(frame)}
        onReset=${reset}
        saved=${saved}
        onSaveAndContinue=${saveAndContinue}
        resize=${settings.resize}
        setResize=${setResize}
        derives=${!!onDerive}
        resizeReady=${resizeReady}
        onResize=${resizeSet}
        resizeInfo=${resizeReady ? resizeInfo : null}
        section=${settings.section}
        onSection=${(section) => setSettings({ section })}
        moreKnobs=${settings.moreKnobs}
        onToggleMore=${() => setSettings({ moreKnobs: !settings.moreKnobs })}
        active=${active}
        held=${held}
        anchors=${settings.anchors}
        setAnchors=${setAnchors}
        anchorActs=${anchorActs}
        MenuButton=${MenuButton}
        size=${frame ? { width: frame.width, height: frame.height } : null}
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
