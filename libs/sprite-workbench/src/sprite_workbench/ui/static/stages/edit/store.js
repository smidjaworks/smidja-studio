"use strict";

// Every frame the user touches, held per folder for the session, and the
// history that got each one where it is. A stage switch remounts the
// component, not this: the maps are module state on purpose. A new save
// upstream writes other frames into the same folder, so what is held is
// dropped when the folder's revision moves on.
//
// A frame record holds its original pixels, its base (the original, or the
// keyed frame once "remove background" ran on it), a mask of what stays, a
// paint layer, and the ops that got it there with a cursor into them. Ops
// are recorded here and replayed here; the tools that produce them live in
// tools/.
//
// The hand work is also kept on the server as it changes (work.py): a frame's
// `kept` is the version last sent, and a reload picks the work up again as one
// "kept work" op over the frame as opened. The ops before it are not kept.

import * as api from "../../api.js";
import { layOver, remember, remembered } from "../../hooks.js";
import {
  alphaOf,
  imageDataOf,
  isBlank,
  maskUrl,
  paintUrl,
  sliceRect,
  writeRect,
} from "./pixels.js";

const HISTORY_CAP = 40;

const STORE = new Map();
const MAX_FOLDERS = 3;
const LOADING = new Map();

// The page's tool settings, kept across remounts like the frames are.
export const SETTINGS = {
  tool: "eraser",
  size: 20,
  hardness: 80,
  opacity: 100,
  pressure: true,
  colour: "#ff3b30",
  // The pencil: how many pixels a click covers, and whether it paints or takes them away.
  pixelSize: 1,
  pencilMode: "draw",
  // The grid between pixels, drawn when they are big enough to tell apart.
  pixelGrid: true,
  // The picker's nearby shades: the window of pixels it reads (odd, a side) and how close a shade must be.
  pickerWindow: 15,
  pickerClose: 12,
  // The magic wand: how near a colour must be to the one clicked, and whether only the region it is in.
  tolerance: 30,
  contiguous: true,
  // How the wand and the lasso lay what they pick onto the selection (select.js HOWS); shift and alt override.
  selectHow: "replace",
  // The selection section (select.js): the rule that picks pixels and how far a darker/lighter step
  // goes (percent). The magic wand's tolerance and contiguous are the two above.
  select: { mode: "band", width: 1, tolerance: 20, keepOutline: true, shade: 20 },
  // The panel section open ("" when all are folded), and whether background's
  // seldom-touched knobs are shown.
  section: "background",
  moreKnobs: false,
  // The median, the foot line and the frame's character box drawn over the picture.
  guides: false,
  bg: {
    method: "smooth", mode: "auto", colour: "#ffffff", tolerance: 12, soft: 0, despill: false, defringe: 2,
    everywhere: false, border: 1, grid: "off", cell: 8, haloWidth: 2, haloTolerance: 128, outlineDark: 60, outlineGap: 1,
  },
  // The size the set is saved at. `preset` is "source", "art", a side in
  // pixels as a string, or "custom" for `width` x `height`.
  resize: {
    preset: "source", width: 64, height: 64, fit: "pad", anchor: "centre", resample: "snap", trim: true,
  },
  // The character's size across the set (size.py): the height frames are brought to ("median", or
  // a typed `height`), where they stand, how far off is off, and how a rescaled frame is resampled.
  character: { target: "median", height: 64, anchor: "feet", flag: 10, resample: "nearest", grow: false },
  // The anchors tool (anchors.js): what a click places, which frames it lands on, the selected point's
  // name, and whether a frame with no pivot is saved with one on its feet.
  anchors: { place: "pivot", apply: "frame", point: "", follow: true, shape: "rect", simplify: 50, convex: false },
};

// What the host remembers is laid over SETTINGS once, on the first mount of
// the session; after that the module object is the truth. The tool in hand
// is not remembered: a reload starts on the eraser.
let recalled = false;
export function recallSettings() {
  if (recalled) return SETTINGS;
  recalled = true;
  const { tool, bg, resize, character, anchors, select, ...rest } = SETTINGS;
  const saved = remembered("edit.settings", { ...rest, bg: null, resize: null, character: null, anchors: null, select: null });
  const { bg: savedBg, resize: savedResize, character: savedCharacter, anchors: savedAnchors, select: savedSelect, ...kept } = saved;
  Object.assign(SETTINGS, kept);
  SETTINGS.bg = layOver(bg, savedBg);
  SETTINGS.resize = layOver(resize, savedResize);
  SETTINGS.character = layOver(character, savedCharacter);
  SETTINGS.anchors = layOver(anchors, savedAnchors);
  SETTINGS.select = layOver(select, savedSelect);
  return SETTINGS;
}

// The size knobs as the save and the preview take them; null keeps the frames'
// own size.
export function resizeKnobs(resize) {
  const { preset, fit, anchor, resample, trim } = resize;
  if (preset === "source") return null;
  if (preset === "art") return { art: true, trim };
  const width = preset === "custom" ? Number(resize.width) : Number(preset);
  const height = preset === "custom" ? Number(resize.height) : width;
  return { width, height, fit, anchor, resample, trim };
}

// The character knobs as the size survey and a normalise take them. A typed height that is
// half entered is not a target yet, so the set's median stands in.
export function normaliseKnobs(character, extra = {}, standing = null) {
  const typed = character.target === "custom"
    ? Number(character.height)
    : character.target === "standing" && standing
    ? standing.height
    : 0;
  return {
    target: typed >= 1 ? typed : null,
    anchor: character.anchor,
    flag: Number(character.flag) || 10,
    resample: character.resample,
    grow: !!character.grow,
    ...extra,
  };
}

export function rememberSettings(settings) {
  const { tool, ...kept } = settings;
  remember("edit.settings", kept);
}

// `revision` is the stage's (see chain.py): left out, the folder's current entry.
export function storeFor(folder, revision) {
  let entry = STORE.get(folder);
  if (!entry || (revision !== undefined && entry.revision !== revision)) {
    // `anchors` is the set's marks (anchors.js), loaded once from the server; `anchored` says the
    // server had a file, so emptying them all still sends the empty set that takes it away.
    entry = { frames: new Map(), saved: false, revision, anchors: null, anchored: false };
  }
  // Most recently used last, and only the last few folders kept: every frame held is
  // about thirteen bytes a pixel, and sets that are no longer being edited are not worth it.
  STORE.delete(folder);
  STORE.set(folder, entry);
  while (STORE.size > MAX_FOLDERS) STORE.delete(STORE.keys().next().value);
  return entry;
}

// The background-removal settings as the server's key route spells them.
export function bgKnobs(bg) {
  return {
    color: bg.mode === "colour" ? bg.colour : "",
    tolerance: bg.tolerance,
    soft: bg.soft,
    despill: bg.despill,
    defringe: bg.defringe,
    everywhere: bg.everywhere,
    border: bg.border,
    method: bg.method,
    // "size" is the page's word for a grid the user counted; the server takes the number.
    grid: bg.grid === "size" ? bg.cell : bg.grid,
    halo_width: bg.haloWidth,
    halo_tolerance: bg.haloTolerance,
    outline_dark: bg.outlineDark,
    outline_gap: bg.outlineGap,
  };
}

// ---- loading ---------------------------------------------------------------

export async function ensureLoaded(folder, index) {
  const store = storeFor(folder);
  const held = store.frames.get(index);
  if (held) return held;
  const key = folder + " " + store.revision + " " + index;
  let pending = LOADING.get(key);
  if (!pending) {
    pending = api.edit
      .source(index, store.revision)
      .then(imageDataOf)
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
          kept: 0,
          thumb: null,
        };
        // A load that outlived its revision is not this one's frame.
        if (storeFor(folder) === store) store.frames.set(index, frame);
        return frame;
      })
      .finally(() => LOADING.delete(key));
    LOADING.set(key, pending);
  }
  return pending;
}

// ---- history ---------------------------------------------------------------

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
  } else if (op.type === "pixels") {
    writeRect(frame.mask, frame.width, op.rect, state.mask, 1);
    writeRect(frame.paint, frame.width, op.rect, state.paint, 4);
  } else if (op.type === "key" || op.type === "reset") {
    frame.base = state.base.slice();
    frame.mask = state.mask.slice();
    if (state.paint) frame.paint = state.paint.slice();
    frame.key = state.key;
  }
}

// Move the cursor to `cursor` (1 = just opened), undoing or redoing on
// the way.
export function jumpTo(frame, cursor) {
  cursor = Math.max(1, Math.min(frame.ops.length, cursor));
  while (frame.cursor > cursor) applyOp(frame, frame.ops[--frame.cursor], "before");
  while (frame.cursor < cursor) applyOp(frame, frame.ops[frame.cursor++], "after");
}

export function touched(frame) {
  return !!frame && frame.cursor > 1;
}

export function canUndo(frame) {
  return !!frame && frame.cursor > 1;
}

export function canRedo(frame) {
  return !!frame && frame.cursor < frame.ops.length;
}

function snapshot(frame, withPaint) {
  return {
    base: frame.base.slice(),
    mask: frame.mask.slice(),
    paint: withPaint ? frame.paint.slice() : null,
    key: frame.key,
  };
}

// ---- recording what the tools did --------------------------------------

// A finished brush stroke on `layer` over `rect`, named `label` in the
// history; `before` is the whole layer as it was when the stroke began.
export function recordStroke(frame, label, layer, rect, before) {
  const channels = layer === "paint" ? 4 : 1;
  pushOp(frame, {
    type: "stroke",
    label,
    layer,
    rect,
    before: sliceRect(before, frame.width, rect, channels),
    after: sliceRect(frame[layer], frame.width, rect, channels),
  });
}

// A finished pencil stroke, or an action on the selection (select.js), over `rect`, which can
// change both layers; `before` is the whole of each as they were when it began.
export function recordPixels(frame, label, rect, before) {
  const slice = (layers) => ({
    mask: sliceRect(layers.mask, frame.width, rect, 1),
    paint: sliceRect(layers.paint, frame.width, rect, 4),
  });
  pushOp(frame, { type: "pixels", label, rect, before: slice(before), after: slice(frame) });
}

// The server's keyed version of the frame becomes its base.
export function applyKey(frame, keyed, knobs) {
  const before = snapshot(frame, false);
  frame.base = new Uint8ClampedArray(keyed.data);
  frame.mask = alphaOf(frame.base);
  frame.key = knobs;
  const label = knobs.method && knobs.method !== "smooth" ? `remove background (${knobs.method})` : "remove background";
  pushOp(frame, { type: "key", label, before, after: snapshot(frame, false) });
}

// Back to the original pixels, as one undoable op.
export function resetFrame(frame) {
  const before = snapshot(frame, true);
  frame.base = frame.orig.slice();
  frame.mask = alphaOf(frame.orig);
  frame.paint = new Uint8ClampedArray(frame.orig.length);
  frame.key = null;
  pushOp(frame, { type: "reset", label: "reset frame", before, after: snapshot(frame, true) });
}

// The work kept on the server for this frame, laid over it as one op, so undoing it is the frame
// as it opened. `entry` is the server's {key, mask, paint}, as exportFrame sends them.
export async function restoreFrame(frame, entry) {
  const before = snapshot(frame, true);
  const layer = async (url) => imageDataOf(await (await fetch(url)).blob());
  if (entry.key) {
    frame.base = new Uint8ClampedArray((await imageDataOf(await api.edit.keyed(frame.index, entry.key))).data);
    frame.key = entry.key;
  }
  frame.mask = entry.mask ? alphaOf((await layer(entry.mask)).data) : alphaOf(frame.base);
  if (entry.paint) frame.paint = new Uint8ClampedArray((await layer(entry.paint)).data);
  pushOp(frame, { type: "reset", label: "kept work", before, after: snapshot(frame, true) });
  frame.version++;
  frame.kept = frame.version;
}

// ---- what goes up on save -----------------------------------------------

// The key's knobs, and each layer only if it differs from what the key alone
// gives. Read off the pixels, not the ops in force: the history is capped, so
// an old erase can have left it while its op is long gone, and undoing back to
// the start must still send nothing. Null when nothing was done to the frame.
// The size preview sends the whole set's hand work after every change, so what
// one frame came to is kept until its version moves on (every finished op bumps it).
function exportFrame(frame) {
  if (frame.exported && frame.exported.version === frame.version) return frame.exported.entry;
  let entry = { key: frame.key };
  const keyed = alphaOf(frame.base);
  if (frame.mask.some((v, i) => v !== keyed[i])) entry.mask = maskUrl(frame);
  if (!isBlank(frame.paint)) entry.paint = paintUrl(frame);
  if (!entry.key && !entry.mask && !entry.paint) entry = null;
  frame.exported = { version: frame.version, entry };
  return entry;
}

// The frames changed since they were last kept, as the work route takes them: null for one whose
// work is all undone. `versions` is what each was at, to mark kept once the server has them.
export function dirtyWork(store) {
  const frames = {};
  const versions = new Map();
  store.frames.forEach((frame, index) => {
    if (frame.version === frame.kept) return;
    frames[index] = exportFrame(frame);
    versions.set(frame, frame.version);
  });
  return { frames, versions };
}

// Every touched frame in the store, by index, as the save route wants it.
export function exportStore(store) {
  const payload = {};
  store.frames.forEach((frame, index) => {
    const entry = exportFrame(frame);
    if (entry) payload[index] = entry;
  });
  return payload;
}
