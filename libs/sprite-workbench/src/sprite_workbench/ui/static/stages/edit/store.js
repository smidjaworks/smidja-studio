"use strict";

// Every frame the user touches, held per folder for the session, and the
// history that got each one where it is. A stage switch remounts the
// component, not this: the maps are module state on purpose. A new save
// upstream writes other frames into the same folder, so what is held is
// dropped when the folder's revision moves on.
//
// A frame record is built here (makeFrame) from the model: its source and
// layer stack (model/layers.js) and the ops that got it there
// (model/history.js); the tools that produce the ops live in tools/.
//
// The hand work is also kept on the server as it changes (work.py): a frame's
// `kept` is the version last sent, and a reload picks the work up again as one
// "kept work" op over the frame as opened. The ops before it are not kept.

import * as api from "../../api.js";
import { layOver, remember, remembered } from "../../hooks.js";
import { imageDataOf } from "./pixels.js";
import { DEFAULT_STACK, KINDS, layerData, layerOf, makeLayer, setSource, workOf } from "./model/layers.js";
import { canRedo, canUndo, jumpTo, recordPatch, recordSwap, startHistory } from "./model/history.js";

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

// A frame record: its original pixels, its source (the original, or what a source operation made
// of it) and layer stack (model/layers.js), its history (model/history.js), a version every finished
// op bumps and `kept`, the version last kept on the server. `base`, `mask`, `paint` and `key` read
// the source and the default stack's layers by their old names.
function makeFrame(index, image) {
  const orig = new Uint8ClampedArray(image.data);
  const frame = { index, width: image.width, height: image.height, orig, source: orig.slice(), sourceOp: null, layers: [] };
  frame.layers = DEFAULT_STACK.map(([id, kind]) => makeLayer(frame, id, kind));
  startHistory(frame);
  Object.assign(frame, { version: 0, kept: 0, thumb: null });
  for (const [name, id] of [["mask", "mask"], ["paint", "paint"]]) {
    Object.defineProperty(frame, name, {
      get: () => layerOf(frame, id).data,
      set: (data) => (layerOf(frame, id).data = data),
    });
  }
  Object.defineProperty(frame, "base", { get: () => frame.source });
  Object.defineProperty(frame, "key", { get: () => (frame.sourceOp ? frame.sourceOp.knobs : null) });
  return frame;
}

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
        const frame = makeFrame(index, image);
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

export { canRedo, canUndo, jumpTo };

export function touched(frame) {
  return !!frame && frame.cursor > 1;
}

// ---- recording what the tools did --------------------------------------

// A finished brush stroke on the layer `layer` over `rect`, named `label` in the
// history; `before` is the whole layer as it was when the stroke began.
export function recordStroke(frame, label, layer, rect, before) {
  recordPatch(frame, label, [layer], rect, { [layer]: before });
}

// A finished pencil stroke, or an action on the selection (select.js), over `rect`, which can
// change both layers; `before` is the whole of each as they were when it began.
export function recordPixels(frame, label, rect, before) {
  recordPatch(frame, label, ["mask", "paint"], rect, before);
}

// The server's keyed version of the frame becomes its source.
export function applyKey(frame, keyed, knobs) {
  const label = knobs.method && knobs.method !== "smooth" ? `remove background (${knobs.method})` : "remove background";
  recordSwap(frame, label, (f) => setSource(f, new Uint8ClampedArray(keyed.data), { op: "remove-background", knobs }));
}

// Back to the original pixels, as one undoable op.
export function resetFrame(frame) {
  recordSwap(frame, "reset frame", (f) => {
    setSource(f, f.orig.slice(), null);
    for (const layer of f.layers) layer.data = KINDS[layer.kind].initial(f);
  });
}

// The work kept on the server for this frame, laid over it as one op, so undoing it is the frame
// as it opened. `entry` is the server's {source, layers}, as workOf sends them; a layer the frame
// has no slot for is added on top.
export async function restoreFrame(frame, entry) {
  const decode = async (url) => imageDataOf(await (await fetch(url)).blob());
  const source = entry.source
    ? new Uint8ClampedArray((await imageDataOf(await api.edit.keyed(frame.index, entry.source.knobs))).data)
    : null;
  const layers = await Promise.all((entry.layers || []).map(async (l) => ({ ...l, data: layerData(l.kind, await decode(l.png)) })));
  recordSwap(frame, "kept work", (f) => {
    if (source) setSource(f, source, entry.source);
    for (const kept of layers) {
      let layer = layerOf(f, kept.id);
      if (!layer) f.layers.push((layer = makeLayer(f, kept.id, kept.kind)));
      layer.data = kept.data;
      layer.visible = kept.visible !== false;
      layer.opacity = kept.opacity ?? 1;
    }
  });
  frame.version++;
  frame.kept = frame.version;
}

// ---- what goes up on save -----------------------------------------------

// The frame's work as the server takes it (model/layers.js workOf): read off the pixels, not the
// ops in force: the history is capped, so an old erase can have left it while its op is long gone,
// and undoing back to the start must still send nothing. Null when nothing was done to the frame.
// The size preview sends the whole set's hand work after every change, so what one frame came to
// is kept until its version moves on (every finished op bumps it).
function exportFrame(frame) {
  if (frame.exported && frame.exported.version === frame.version) return frame.exported.entry;
  const entry = workOf(frame);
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
