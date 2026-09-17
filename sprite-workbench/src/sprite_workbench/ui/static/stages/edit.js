"use strict";

// The edit stage: a workspace from spec/new_partial_design.html. A tool rail
// (hand, restore brush, eraser, colour brush, magic eraser), an options bar
// that follows the tool, the frame on a checkerboard at its own pixels,
// a properties panel where background removal is an explicit action -- on
// this frame or on a checked batch -- with the frame's history beside it,
// and a filmstrip of every frame underneath.
//
// Every frame the user touches is held here, per folder, for the session:
// its original pixels, its base (the original, or the keyed frame once
// "remove background" ran on it), a mask of what stays, a paint layer, and
// the ops that got it there. Strokes are arithmetic on those arrays, not
// canvas compositing, so hardness and opacity are exact. Save sends, per
// touched frame, the key's knobs and the two layers as PNGs; the server
// keys the frame again with the same library call and bakes the layers in.

import { useEffect, useLayoutEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../html.js";
import { getJson, postJson } from "../api.js";
import { useBanner } from "../components.js";
import {
  IconBrush,
  IconEraser,
  IconHand,
  IconPalette,
  IconRedo,
  IconUndo,
  IconWand,
} from "../icons.js";

const TOOLS = [
  { id: "hand", label: "hand", Icon: IconHand, key: "h",
    hint: "drag to pan · scroll to zoom · hold space with any tool" },
  { id: "restore", label: "restore brush", Icon: IconBrush, key: "b",
    hint: "paint to bring back the original pixels · [ ] resize" },
  { id: "eraser", label: "eraser", Icon: IconEraser, key: "e",
    hint: "paint to erase · [ ] resize · alt restores" },
  { id: "colour", label: "colour brush", Icon: IconPalette, key: "c",
    hint: "paint a colour · [ ] resize" },
  { id: "wand", label: "magic eraser", Icon: IconWand, key: "w",
    hint: "click a colour region to erase it" },
];
const BRUSH_LIKE = new Set(["restore", "eraser", "colour"]);
const STROKE_LABEL = { restore: "restore brush", eraser: "eraser stroke", colour: "colour brush" };
const HISTORY_CAP = 40;
const MIN_ZOOM = 0.25;
const MAX_ZOOM = 32;
const TINT = [226, 121, 63]; // the brand orange, for the mask preview

// The page's tool settings and every touched frame, per folder, for the
// session -- a stage switch remounts the component, not this.
const STORE = new Map();
const LOADING = new Map();
const SETTINGS = {
  tool: "eraser",
  size: 20,
  hardness: 80,
  opacity: 100,
  pressure: true,
  colour: "#ff3b30",
  tolerance: 30,
  contiguous: true,
  bg: { mode: "auto", colour: "#ffffff", tolerance: 12, soft: 0, despill: false, everywhere: false, border: 1 },
};

function storeFor(folder) {
  let entry = STORE.get(folder);
  if (!entry) {
    entry = { frames: new Map(), saved: false };
    STORE.set(folder, entry);
  }
  return entry;
}

function bgKnobs(bg) {
  return {
    color: bg.mode === "colour" ? bg.colour : "",
    tolerance: bg.tolerance,
    soft: bg.soft,
    despill: bg.despill,
    everywhere: bg.everywhere,
    border: bg.border,
  };
}

function knobQuery(knobs) {
  return new URLSearchParams(
    Object.fromEntries(Object.entries(knobs).map(([k, v]) => [k, String(v)]))
  ).toString();
}

function pct(share) {
  return `${Math.round(share * 100)}%`;
}

function hexToRgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

// ---- pixels -------------------------------------------------------------

function makeCanvas(width, height) {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  return canvas;
}

async function fetchImageData(url) {
  const response = await fetch(url);
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(data.error || response.statusText);
  }
  const bitmap = await createImageBitmap(await response.blob());
  const canvas = makeCanvas(bitmap.width, bitmap.height);
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(bitmap, 0, 0);
  bitmap.close();
  return ctx.getImageData(0, 0, canvas.width, canvas.height);
}

function alphaOf(rgba) {
  const mask = new Uint8ClampedArray(rgba.length / 4);
  for (let i = 0; i < mask.length; i++) mask[i] = rgba[i * 4 + 3];
  return mask;
}

// The frame as it is right now, drawn into `out` over `rect`: base under
// the mask's alpha, the paint over that. With previewMask on, the mask
// itself as a flat tint so the checker shows through what is gone.
function composite(frame, out, rect, previewMask) {
  const { width, base, mask, paint } = frame;
  const d = out.data;
  for (let y = rect.y; y < rect.y + rect.h; y++) {
    for (let x = rect.x; x < rect.x + rect.w; x++) {
      const i = y * width + x;
      const j = i * 4;
      if (previewMask) {
        d[j] = TINT[0];
        d[j + 1] = TINT[1];
        d[j + 2] = TINT[2];
        d[j + 3] = mask[i];
        continue;
      }
      const ap = paint[j + 3];
      if (ap === 0) {
        d[j] = base[j];
        d[j + 1] = base[j + 1];
        d[j + 2] = base[j + 2];
        d[j + 3] = mask[i];
        continue;
      }
      const sa = ap / 255;
      const ba = (mask[i] / 255) * (1 - sa);
      const oa = sa + ba;
      d[j] = (paint[j] * sa + base[j] * ba) / oa;
      d[j + 1] = (paint[j + 1] * sa + base[j + 1] * ba) / oa;
      d[j + 2] = (paint[j + 2] * sa + base[j + 2] * ba) / oa;
      d[j + 3] = oa * 255;
    }
  }
}

function fullRect(frame) {
  return { x: 0, y: 0, w: frame.width, h: frame.height };
}

function unionRect(a, b) {
  if (!a) return { ...b };
  const x = Math.min(a.x, b.x);
  const y = Math.min(a.y, b.y);
  return {
    x,
    y,
    w: Math.max(a.x + a.w, b.x + b.w) - x,
    h: Math.max(a.y + a.h, b.y + b.h) - y,
  };
}

function sliceRect(layer, width, rect, channels) {
  const out = new Uint8ClampedArray(rect.w * rect.h * channels);
  for (let row = 0; row < rect.h; row++) {
    const from = ((rect.y + row) * width + rect.x) * channels;
    out.set(layer.subarray(from, from + rect.w * channels), row * rect.w * channels);
  }
  return out;
}

function writeRect(layer, width, rect, data, channels) {
  for (let row = 0; row < rect.h; row++) {
    const to = ((rect.y + row) * width + rect.x) * channels;
    layer.set(data.subarray(row * rect.w * channels, (row + 1) * rect.w * channels), to);
  }
}

function isBlank(layer) {
  return !new Uint32Array(layer.buffer).some((v) => v !== 0);
}

function layerUrl(frame, fill) {
  const canvas = makeCanvas(frame.width, frame.height);
  const ctx = canvas.getContext("2d");
  const image = ctx.createImageData(frame.width, frame.height);
  fill(image.data);
  ctx.putImageData(image, 0, 0);
  return canvas.toDataURL("image/png");
}

function maskUrl(frame) {
  return layerUrl(frame, (d) => {
    for (let i = 0; i < frame.mask.length; i++) {
      d[i * 4] = d[i * 4 + 1] = d[i * 4 + 2] = 255;
      d[i * 4 + 3] = frame.mask[i];
    }
  });
}

function paintUrl(frame) {
  return layerUrl(frame, (d) => d.set(frame.paint));
}

// A 64px tile of the frame as it is now, for the filmstrip.
function thumbOf(frame) {
  const full = makeCanvas(frame.width, frame.height);
  const ctx = full.getContext("2d");
  const image = ctx.createImageData(frame.width, frame.height);
  composite(frame, image, fullRect(frame), false);
  ctx.putImageData(image, 0, 0);
  const tile = makeCanvas(64, 64);
  const scale = Math.min(64 / frame.width, 64 / frame.height);
  const w = Math.max(1, Math.round(frame.width * scale));
  const h = Math.max(1, Math.round(frame.height * scale));
  const tctx = tile.getContext("2d");
  tctx.imageSmoothingEnabled = scale < 1;
  tctx.drawImage(full, Math.floor((64 - w) / 2), Math.floor((64 - h) / 2), w, h);
  return tile.toDataURL("image/png");
}

// ---- frames and their history -------------------------------------------

async function ensureLoaded(folder, index) {
  const store = storeFor(folder);
  const held = store.frames.get(index);
  if (held) return held;
  const key = folder + " " + index;
  let pending = LOADING.get(key);
  if (!pending) {
    pending = fetchImageData(`/edit/source/${index}`)
      .then((image) => {
        const orig = new Uint8ClampedArray(image.data);
        const frame = {
          index,
          width: image.width,
          height: image.height,
          orig,
          base: orig.slice(),
          mask: alphaOf(orig),
          paint: new Uint8ClampedArray(orig.length),
          key: null,
          ops: [{ type: "open", label: "open frame" }],
          cursor: 1,
          version: 0,
          thumb: null,
        };
        store.frames.set(index, frame);
        return frame;
      })
      .finally(() => LOADING.delete(key));
    LOADING.set(key, pending);
  }
  return pending;
}

function pushOp(frame, op) {
  frame.ops.length = frame.cursor;
  frame.ops.push(op);
  if (frame.ops.length > HISTORY_CAP + 1) frame.ops.splice(1, frame.ops.length - HISTORY_CAP - 1);
  frame.cursor = frame.ops.length;
}

function applyOp(frame, op, side) {
  const state = op[side];
  if (op.type === "stroke") {
    writeRect(frame[op.layer], frame.width, op.rect, state, op.layer === "paint" ? 4 : 1);
  } else if (op.type === "wand") {
    writeRect(frame.mask, frame.width, op.rect, state, 1);
  } else if (op.type === "key" || op.type === "reset") {
    frame.base = state.base.slice();
    frame.mask = state.mask.slice();
    if (state.paint) frame.paint = state.paint.slice();
    frame.key = state.key;
  }
}

function jumpTo(frame, cursor) {
  cursor = Math.max(1, Math.min(frame.ops.length, cursor));
  while (frame.cursor > cursor) applyOp(frame, frame.ops[--frame.cursor], "before");
  while (frame.cursor < cursor) applyOp(frame, frame.ops[frame.cursor++], "after");
}

function touched(frame) {
  return frame.cursor > 1;
}

function snapshot(frame, withPaint) {
  return {
    base: frame.base.slice(),
    mask: frame.mask.slice(),
    paint: withPaint ? frame.paint.slice() : null,
    key: frame.key,
  };
}

// What goes up on save: the key's knobs, and each layer only if an op in
// force actually touched it -- an untouched mask is the key's own alpha.
function exportFrame(frame) {
  const ops = frame.ops.slice(1, frame.cursor);
  if (!ops.length) return null;
  const maskTouched = ops.some(
    (op) => op.type === "wand" || op.type === "reset" || (op.type === "stroke" && op.layer === "mask")
  );
  const paintTouched = ops.some(
    (op) => op.type === "reset" || (op.type === "stroke" && op.layer === "paint")
  );
  const entry = { key: frame.key };
  if (maskTouched) entry.mask = maskUrl(frame);
  if (paintTouched && !isBlank(frame.paint)) entry.paint = paintUrl(frame);
  if (!entry.key && !entry.mask && !entry.paint) return null;
  return entry;
}

// ---- the tools' arithmetic ----------------------------------------------

// One round stamp of coverage 0..1 per pixel, then `apply(i, j, c)` for
// each pixel it covers -- i the pixel, j its RGBA offset.
function stamp(frame, cx, cy, radius, hardness, strength, apply) {
  const { width, height } = frame;
  const x0 = Math.max(0, Math.floor(cx - radius));
  const x1 = Math.min(width - 1, Math.ceil(cx + radius));
  const y0 = Math.max(0, Math.floor(cy - radius));
  const y1 = Math.min(height - 1, Math.ceil(cy + radius));
  let rect = null;
  for (let y = y0; y <= y1; y++) {
    for (let x = x0; x <= x1; x++) {
      const d = Math.hypot(x + 0.5 - cx, y + 0.5 - cy) / radius;
      if (d > 1) continue;
      let c = hardness >= 1 || d <= hardness ? 1 : 1 - (d - hardness) / (1 - hardness);
      c *= strength;
      if (c <= 0) continue;
      const i = y * width + x;
      apply(i, i * 4, c);
      rect = unionRect(rect, { x, y, w: 1, h: 1 });
    }
  }
  return rect;
}

function eraseAt(frame) {
  return (i, j, c) => {
    frame.mask[i] = frame.mask[i] * (1 - c);
  };
}

function restoreAt(frame) {
  return (i, j, c) => {
    frame.mask[i] = frame.mask[i] + (frame.orig[j + 3] - frame.mask[i]) * c;
  };
}

function paintAt(frame, rgb) {
  const paint = frame.paint;
  return (i, j, c) => {
    const ap = paint[j + 3] / 255;
    const oa = c + ap * (1 - c);
    for (let k = 0; k < 3; k++) {
      paint[j + k] = (rgb[k] * c + paint[j + k] * ap * (1 - c)) / oa;
    }
    paint[j + 3] = oa * 255;
  };
}

// The magic eraser: every pixel of the base within tolerance of the one
// clicked -- flood-filled from it, or anywhere in the frame -- loses its
// alpha. Returns the rect it changed, or null.
function wand(frame, px, py, tolerance, contiguous) {
  const { width, height, base, mask } = frame;
  const start = py * width + px;
  if (mask[start] === 0) return null;
  const limit = tolerance * 2.55;
  const r0 = base[start * 4];
  const g0 = base[start * 4 + 1];
  const b0 = base[start * 4 + 2];
  const matches = (i) =>
    mask[i] > 0 &&
    Math.abs(base[i * 4] - r0) <= limit &&
    Math.abs(base[i * 4 + 1] - g0) <= limit &&
    Math.abs(base[i * 4 + 2] - b0) <= limit;
  let rect = null;
  const take = (i) => {
    mask[i] = 0;
    rect = unionRect(rect, { x: i % width, y: Math.floor(i / width), w: 1, h: 1 });
  };
  if (!contiguous) {
    for (let i = 0; i < mask.length; i++) if (matches(i)) take(i);
    return rect;
  }
  const seen = new Uint8Array(mask.length);
  const stack = [start];
  seen[start] = 1;
  while (stack.length) {
    const i = stack.pop();
    if (!matches(i)) continue;
    take(i);
    const x = i % width;
    const y = (i - x) / width;
    if (x > 0 && !seen[i - 1]) { seen[i - 1] = 1; stack.push(i - 1); }
    if (x < width - 1 && !seen[i + 1]) { seen[i + 1] = 1; stack.push(i + 1); }
    if (y > 0 && !seen[i - width]) { seen[i - width] = 1; stack.push(i - width); }
    if (y < height - 1 && !seen[i + width]) { seen[i + width] = 1; stack.push(i + width); }
  }
  return rect;
}

// ---- small pieces of the page ---------------------------------------------

function ValueChip({ children }) {
  return html`<span class="value-chip">${children}</span>`;
}

function OptionSlider({ label, min, max, value, unit, onInput }) {
  return html`<label class="option">
    ${label}
    <input type="range" min=${min} max=${max} value=${value} onInput=${onInput} />
    <${ValueChip}>${value}${unit || ""}<//>
  </label>`;
}

function Check({ label, checked, onChange }) {
  return html`<label class="option check">
    <input type="checkbox" checked=${checked} onChange=${onChange} />
    <span class="box">${checked ? "✓" : ""}</span>
    ${label}
  </label>`;
}

// ---- the stage ------------------------------------------------------------

export function EditStage({ stage, onSaved, onContinue }) {
  const folder = stage.input;
  const store = storeFor(folder);
  const [frames, setFrames] = useState([]);
  const [active, setActive] = useState(0);
  const [checked, setChecked] = useState(() => new Set());
  const [settings, setSettingsState] = useState(() => ({ ...SETTINGS, bg: { ...SETTINGS.bg } }));
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [previewMask, setPreviewMask] = useState(false);
  const [spaceHeld, setSpaceHeld] = useState(false);
  const [altHeld, setAltHeld] = useState(false);
  const [hovering, setHovering] = useState(false);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(store.saved);
  const [tick, setTick] = useState(0);
  const [showBanner, banner] = useBanner();

  const viewport = useRef(null);
  const canvas = useRef(null);
  const cursorEl = useRef(null);
  const display = useRef(null);
  const dirty = useRef(null);
  const raf = useRef(0);
  const stroke = useRef(null);
  const drag = useRef(null);
  const fitted = useRef(null);
  // Fresh values for the keyboard and pointer handlers, which are bound once.
  const live = useRef({});
  live.current = { settings, zoom, pan, active, checked, previewMask, spaceHeld, altHeld, frames };

  const setSettings = (patch) => {
    setSettingsState((was) => {
      const next = { ...was, ...patch, bg: { ...was.bg, ...(patch.bg || {}) } };
      Object.assign(SETTINGS, next);
      return next;
    });
  };
  const setBg = (patch) => setSettings({ bg: patch });

  const frame = store.frames.get(active) || null;
  const tool = TOOLS.find((t) => t.id === settings.tool) || TOOLS[2];
  const effectiveTool = () => {
    const { settings: s, spaceHeld: space, altHeld: alt } = live.current;
    if (space) return "hand";
    if (alt && s.tool === "eraser") return "restore";
    return s.tool;
  };
  const bump = () => setTick((t) => t + 1);

  useEffect(() => {
    getJson("/edit/frames.json")
      .then((data) => setFrames(data.frames))
      .catch((error) => showBanner(String(error), true));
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
      .catch((error) => showBanner(String(error), true));
    return () => {
      cancelled = true;
    };
  }, [folder, active]);

  // Checked frames are stroke targets, so they have to be in memory.
  useEffect(() => {
    checked.forEach((index) => {
      ensureLoaded(folder, index).then(bump).catch((error) => showBanner(String(error), true));
    });
  }, [checked]);

  // Draw the whole active frame whenever something other than a stroke
  // changed it; strokes draw their own dirty rects as they go.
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
  }, [frame, frame && frame.version, previewMask, tick]);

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
    const c = centre || { x: v.clientWidth / 2, y: v.clientHeight / 2 };
    const z = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, z0 * factor));
    setPan({ x: c.x - ((c.x - p0.x) * z) / z0, y: c.y - ((c.y - p0.y) * z) / z0 });
    setZoom(z);
  }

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

  const targetIndices = () => {
    const { active: a, checked: c } = live.current;
    return [a, ...[...c].filter((i) => i !== a)];
  };

  const finishOps = (touchedFrames) => {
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

  const applyFor = (f, which) => {
    const s = live.current.settings;
    if (which === "eraser") return eraseAt(f);
    if (which === "restore") return restoreAt(f);
    return paintAt(f, hexToRgb(s.colour));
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
      const channels = s.layer === "paint" ? 4 : 1;
      const f = target.frame;
      pushOp(f, {
        type: "stroke",
        label: STROKE_LABEL[s.tool],
        layer: s.layer,
        rect: target.rect,
        before: sliceRect(target.before, f.width, target.rect, channels),
        after: sliceRect(f[s.layer], f.width, target.rect, channels),
      });
      changed.push(f);
    }
    finishOps(changed);
  }

  const onPointerDown = (event) => {
    if (event.button !== 0) return;
    const which = effectiveTool();
    if (which === "hand") {
      drag.current = { pointerId: event.pointerId, from: viewportPoint(event), pan: live.current.pan };
      viewport.current.setPointerCapture(event.pointerId);
      return;
    }
    if (!store.frames.get(live.current.active)) return;
    const p = pixelAt(event);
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
        pushOp(f, {
          type: "wand",
          label: "magic eraser",
          rect,
          before: sliceRect(before, f.width, rect, 1),
          after: sliceRect(f.mask, f.width, rect, 1),
        });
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
        apply: applyFor(f, which),
      })),
    };
    viewport.current.setPointerCapture(event.pointerId);
    stampAll(p, pressureOf(event));
  };

  const onPointerMove = (event) => {
    if (cursorEl.current) {
      const p = viewportPoint(event);
      cursorEl.current.style.left = p.x + "px";
      cursorEl.current.style.top = p.y + "px";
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
      stampAll(pixelAt(sample), pressureOf(sample));
    }
  };

  const onPointerUp = () => {
    drag.current = null;
    endStroke();
  };

  const onWheel = (event) => {
    event.preventDefault();
    zoomBy(event.deltaY < 0 ? 1.25 : 0.8, viewportPoint(event));
  };

  // ---- actions

  async function removeBackground() {
    const indices = targetIndices();
    setBusy(true);
    try {
      const knobs = bgKnobs(live.current.settings.bg);
      const changed = [];
      for (const index of indices) {
        const f = await ensureLoaded(folder, index);
        const keyed = await fetchImageData(`/edit/frame/${index}?${knobQuery(knobs)}`);
        const before = snapshot(f, false);
        f.base = new Uint8ClampedArray(keyed.data);
        f.mask = alphaOf(f.base);
        f.key = knobs;
        pushOp(f, { type: "key", label: "remove background", before, after: snapshot(f, false) });
        changed.push(f);
      }
      finishOps(changed);
    } catch (error) {
      showBanner(String(error), true);
    } finally {
      setBusy(false);
    }
  }

  function resetFrame() {
    if (!frame) return;
    const before = snapshot(frame, true);
    frame.base = frame.orig.slice();
    frame.mask = alphaOf(frame.orig);
    frame.paint = new Uint8ClampedArray(frame.orig.length);
    frame.key = null;
    pushOp(frame, { type: "reset", label: "reset frame", before, after: snapshot(frame, true) });
    finishOps([frame]);
  }

  function undo() {
    const f = store.frames.get(live.current.active);
    if (!f || f.cursor <= 1) return;
    jumpTo(f, f.cursor - 1);
    finishOps([f]);
  }

  function redo() {
    const f = store.frames.get(live.current.active);
    if (!f || f.cursor >= f.ops.length) return;
    jumpTo(f, f.cursor + 1);
    finishOps([f]);
  }

  function stepFrame(delta) {
    const n = live.current.frames.length;
    if (!n) return;
    setActive((a) => (a + delta + n) % n);
  }

  async function save() {
    const payload = {};
    store.frames.forEach((f, index) => {
      const entry = exportFrame(f);
      if (entry) payload[index] = entry;
    });
    setBusy(true);
    try {
      const data = await postJson("/edit/save", { frames: payload });
      showBanner(
        `written to ${data.output} (${data.written} images, ${data.keyed} keyed, ` +
          `${data.edited} edited by hand, ${pct(data.cleared)} cleared)`
      );
      store.saved = true;
      setSaved(true);
      if (onSaved) onSaved();
      return true;
    } catch (error) {
      showBanner(String(error), true);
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
      } else if (key === " ") {
        event.preventDefault();
        setSpaceHeld(true);
      } else if (key === "alt") {
        event.preventDefault();
        setAltHeld(true);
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
  const currentTool = TOOLS.find((t) => t.id === current) || tool;
  const brushLike = BRUSH_LIKE.has(current);
  const keyedCount = [...store.frames.values()].filter((f) => f.key).length;
  const batch = checked.size > 1 || (checked.size === 1 && !checked.has(active));
  const batchCount = targetIndices().length;
  const target = batchCount > 1 ? `${batchCount} frames` : "this frame";
  const canUndo = frame && frame.cursor > 1;
  const canRedo = frame && frame.cursor < frame.ops.length;
  const cursorPx = Math.max(4, settings.size * zoom);

  const toggleChecked = (index) =>
    setChecked((was) => {
      const next = new Set(was);
      next.has(index) ? next.delete(index) : next.add(index);
      return next;
    });

  return html`<div class="edit-page">
    <div class="edit-options">
      <span class="tool-name">
        <span class="tool-glyph"><${currentTool.Icon} size=${13} /></span>
        ${currentTool.label}
      </span>
      <span class="vsep"></span>
      ${brushLike &&
      html`<${OptionSlider} label="size" min="1" max="200" value=${settings.size}
          onInput=${(e) => setSettings({ size: Number(e.currentTarget.value) })} />
        <${OptionSlider} label="hardness" min="0" max="100" value=${settings.hardness} unit="%"
          onInput=${(e) => setSettings({ hardness: Number(e.currentTarget.value) })} />
        <${OptionSlider} label="opacity" min="1" max="100" value=${settings.opacity} unit="%"
          onInput=${(e) => setSettings({ opacity: Number(e.currentTarget.value) })} />
        ${current === "colour" &&
        html`<label class="option">colour
          <input type="color" class="swatch" value=${settings.colour}
                 onInput=${(e) => setSettings({ colour: e.currentTarget.value })} />
        </label>`}
        <span class="vsep"></span>
        <${Check} label="pen pressure" checked=${settings.pressure}
          onChange=${(e) => setSettings({ pressure: e.currentTarget.checked })} />`}
      ${current === "wand" &&
      html`<${OptionSlider} label="tolerance" min="0" max="100" value=${settings.tolerance}
          onInput=${(e) => setSettings({ tolerance: Number(e.currentTarget.value) })} />
        <${Check} label="contiguous" checked=${settings.contiguous}
          onChange=${(e) => setSettings({ contiguous: e.currentTarget.checked })} />`}
      ${current === "hand" && html`<span class="option-hint">${currentTool.hint}</span>`}
      <span class="grow"></span>
      <button class="square-btn" title="undo (ctrl+z)" disabled=${!canUndo} onClick=${undo}>
        <${IconUndo} size=${14} />
      </button>
      <button class="square-btn" title="redo (ctrl+shift+z)" disabled=${!canRedo} onClick=${redo}>
        <${IconRedo} size=${14} />
      </button>
    </div>

    <div class="edit-body">
      <div class="tool-rail">
        ${TOOLS.map(
          (t, i) => html`${i === 1 && html`<span class="rail-sep"></span>`}
            <button
              key=${t.id}
              class=${"tool" + (t.id === current ? " on" : "")}
              title=${t.label + " (" + t.key + ")"}
              onClick=${() => setSettings({ tool: t.id })}
            >
              <${t.Icon} size=${16} />
              <span class="tool-key">${t.key}</span>
            </button>`
        )}
      </div>

      <div
        class=${"edit-viewport" + (current === "hand" ? " hand" : "")}
        ref=${viewport}
        onPointerDown=${onPointerDown}
        onPointerMove=${onPointerMove}
        onPointerUp=${onPointerUp}
        onPointerCancel=${onPointerUp}
        onLostPointerCapture=${onPointerUp}
        onPointerLeave=${() => setHovering(false)}
        onPointerEnter=${() => setHovering(true)}
        onWheel=${onWheel}
      >
        ${frame &&
        html`<div
          class="frame-wrap"
          style=${`left:${pan.x}px;top:${pan.y}px;width:${frame.width * zoom}px;height:${frame.height * zoom}px`}
        >
          <canvas class="pixels" ref=${canvas}></canvas>
        </div>`}
        ${brushLike &&
        html`<div class="brush-cursor" ref=${cursorEl}
             style=${`width:${cursorPx}px;height:${cursorPx}px;display:${hovering ? "block" : "none"}`}></div>`}
        <div class="hud top-left">
          <span class="hud-chip">frame ${active + 1}/${frames.length}</span>
          ${frame && html`<span class="hud-chip">${frame.width}×${frame.height}</span>`}
          ${batch && html`<span class="hud-chip batch">batch · ${batchCount} frames</span>`}
        </div>
        <div class="hud bottom-right zoom-box">
          <button title="zoom out (-)" onClick=${() => zoomBy(1 / 1.5)}>−</button>
          <span class="zoom-label">${Math.round(zoom * 100)}%</span>
          <button title="zoom in (+)" onClick=${() => zoomBy(1.5)}>+</button>
          <span class="vsep"></span>
          <button class="fit" title="fit (0)" onClick=${() => fit(frame)}>fit</button>
        </div>
        <div class="hud bottom-left hud-hint">${currentTool.hint}</div>
        ${!frame && html`<div class="hud centre hud-hint">loading frame…</div>`}
      </div>

      <div class="edit-panel">
        <section class="panel-section">
          <div class="panel-head"><span>background removal</span></div>
          <div class="panel-body">
            <div class="field">
              <span class="field-label">mode</span>
              <div class="pills">
                <button class=${"pill" + (settings.bg.mode === "auto" ? " on" : "")}
                        onClick=${() => setBg({ mode: "auto" })}>auto</button>
                <button class=${"pill" + (settings.bg.mode === "colour" ? " on" : "")}
                        onClick=${() => setBg({ mode: "colour" })}>colour key</button>
              </div>
            </div>
            ${settings.bg.mode === "colour"
              ? html`<div class="field row">
                  <span class="field-label">colour</span>
                  <input type="color" class="swatch" value=${settings.bg.colour}
                         onInput=${(e) => setBg({ colour: e.currentTarget.value })} />
                </div>`
              : html`<div class="field">
                  <span class="field-label">sample depth <b>${settings.bg.border}px</b></span>
                  <input type="range" min="1" max="8" value=${settings.bg.border}
                         onInput=${(e) => setBg({ border: Number(e.currentTarget.value) })} />
                </div>`}
            <div class="field">
              <span class="field-label">tolerance <b>${settings.bg.tolerance}</b></span>
              <input type="range" min="0" max="128" value=${settings.bg.tolerance}
                     onInput=${(e) => setBg({ tolerance: Number(e.currentTarget.value) })} />
            </div>
            <div class="field">
              <span class="field-label">edge feather <b>${settings.bg.soft}px</b></span>
              <input type="range" min="0" max="64" value=${settings.bg.soft}
                     onInput=${(e) => setBg({ soft: Number(e.currentTarget.value) })} />
            </div>
            <${Check} label="despill faded edges" checked=${settings.bg.despill}
              onChange=${(e) => setBg({ despill: e.currentTarget.checked })} />
            <${Check} label="everywhere, not just from the edge" checked=${settings.bg.everywhere}
              onChange=${(e) => setBg({ everywhere: e.currentTarget.checked })} />
            <button class="btn filled stacked" disabled=${busy || !frame} onClick=${removeBackground}>
              <span>remove background</span>
              <small>applies to ${target}</small>
            </button>
            <button class=${"btn tonal small" + (previewMask ? " on" : "")}
                    onClick=${() => setPreviewMask((p) => !p)}>
              ${previewMask ? "show frame" : "preview mask"}
            </button>
          </div>
        </section>

        <section class="panel-section">
          <div class="panel-head">
            <span>frames</span>
            <span class="panel-meta">${keyedCount}/${frames.length} cleaned</span>
          </div>
          <div class="panel-body">
            <div class="pair">
              <button class="btn tonal small"
                      onClick=${() => setChecked(new Set(frames.map((f) => f.index)))}>
                select all
              </button>
              <button class="btn tonal small" onClick=${() => setChecked(new Set())}>clear</button>
            </div>
            <p class="panel-hint">
              ${batchCount > 1
                ? `strokes and background removal apply to all ${batchCount} checked frames. Uncheck to edit one at a time.`
                : "check frames in the strip below to edit them together."}
            </p>
          </div>
        </section>

        <section class="panel-section">
          <div class="panel-head"><span>history</span></div>
          <div class="panel-body history">
            ${frame
              ? frame.ops.map(
                  (op, i) => html`<button
                    key=${i}
                    class=${"history-item" + (i === frame.cursor - 1 ? " on" : "") + (i >= frame.cursor ? " undone" : "")}
                    onClick=${() => {
                      jumpTo(frame, i + 1);
                      finishOps([frame]);
                    }}
                  >
                    <span class="dot"></span>${op.label}
                  </button>`
                )
              : html`<p class="panel-hint">loading…</p>`}
          </div>
        </section>

        <span class="grow"></span>
        <div class="panel-foot">
          <button class="btn tonal small" disabled=${!frame || !touched(frame)} onClick=${resetFrame}>
            reset frame
          </button>
          <button class="btn filled" disabled=${busy} onClick=${saveAndContinue}>
            ${saved ? "continue to pack →" : "save & continue to pack →"}
          </button>
        </div>
      </div>
    </div>

    <div class="filmstrip">
      ${frames.map((f) => {
        const held = store.frames.get(f.index);
        const on = f.index === active;
        const isChecked = checked.has(f.index);
        const dim = checked.size > 0 && !isChecked && !on;
        return html`<div
          key=${f.index}
          class=${"film-tile" + (on ? " on" : "") + (dim ? " dim" : "")}
          title=${f.name}
          onClick=${() => setActive(f.index)}
        >
          <img src=${held && held.thumb ? held.thumb : `/edit/source/${f.index}?w=128`}
               alt=${f.name} draggable="false" loading="lazy" />
          ${held && held.key && html`<span class="keyed-mark">✓</span>`}
          <button
            class=${"tile-check" + (isChecked ? " on" : "")}
            title=${isChecked ? "uncheck" : "check for a batch"}
            onClick=${(event) => {
              event.stopPropagation();
              toggleChecked(f.index);
            }}
          >
            ${isChecked ? "✓" : ""}
          </button>
          <span class="tile-num">${String(f.index + 1).padStart(3, "0")}</span>
        </div>`;
      })}
    </div>
    ${banner}
  </div>`;
}
