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
//
// The set's layer layout (model/layout.js) is the entry's `layout`: every frame
// held is laid out by it, and it is kept on the server with the work.

import * as api from "../api.js";
import { layOver, remember, remembered } from "../stage_hooks.js";
import { imageDataOf } from "./pixels.js";
import { KINDS, layerData, layerOf, setSource, workOf } from "./model/layers.js";
import { conform, defaultLayout, layoutWire } from "./model/layout.js";
import { canRedo, canUndo, jumpTo, recordSwap, startHistory } from "./model/history.js";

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
  // The transform tool (transforming.js): what a turn does at the edges ("grow" the canvas or
  // "crop"), how a free angle resamples ("nearest" keeps pixel art crisp, "smooth"), and what it
  // lands on ("frame": this frame and the checked, "selection", "every" frame).
  transform: { edges: "grow", pixels: "nearest", on: "frame" },
};

// What the host remembers is laid over SETTINGS once, on the first mount of
// the session; after that the module object is the truth. The tool in hand
// is not remembered: a reload starts on the eraser.
let recalled = false;
export function recallSettings() {
  if (recalled) return SETTINGS;
  recalled = true;
  const { tool, bg, resize, character, anchors, select, transform, ...rest } = SETTINGS;
  const saved = remembered("edit.settings", { ...rest, bg: null, resize: null, character: null, anchors: null, select: null, transform: null });
  const { bg: savedBg, resize: savedResize, character: savedCharacter, anchors: savedAnchors, select: savedSelect, transform: savedTransform, ...kept } = saved;
  Object.assign(SETTINGS, kept);
  SETTINGS.bg = layOver(bg, savedBg);
  SETTINGS.resize = layOver(resize, savedResize);
  SETTINGS.character = layOver(character, savedCharacter);
  SETTINGS.anchors = layOver(anchors, savedAnchors);
  SETTINGS.select = layOver(select, savedSelect);
  SETTINGS.transform = layOver(transform, savedTransform);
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
    entry = { frames: new Map(), saved: false, revision, anchors: null, anchored: false, layout: defaultLayout() };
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
// op bumps and `kept`, the version last kept on the server.
function makeFrame(index, image, layout) {
  const orig = new Uint8ClampedArray(image.data);
  // `origSize` is the original's, which a reset goes back to after a turn grew or swapped the size.
  const origSize = { width: image.width, height: image.height };
  const frame = { index, width: image.width, height: image.height, orig, origSize, source: orig.slice(), sourceOp: null, layers: [] };
  conform(frame, layout);
  startHistory(frame);
  Object.assign(frame, { version: 0, kept: 0, thumb: null });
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
        const frame = makeFrame(index, image, store.layout);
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

// ---- what actions do to a frame ---------------------------------------

// The server's keyed version of the frame becomes its source.
export function applyKey(frame, keyed, knobs) {
  const label = knobs.method && knobs.method !== "smooth" ? `remove background (${knobs.method})` : "remove background";
  recordSwap(frame, label, (f) => setSource(f, new Uint8ClampedArray(keyed.data), { op: "remove-background", knobs }));
}

// Back to the original pixels, as one undoable op.
export function resetFrame(frame) {
  recordSwap(frame, "reset frame", (f) => {
    if (f.width !== f.origSize.width || f.height !== f.origSize.height) {
      Object.assign(f, f.origSize, { selection: null, selectionCount: 0, selectionPath: "" });
    }
    setSource(f, f.orig.slice(), null);
    for (const layer of f.layers) layer.data = KINDS[layer.kind].initial(f);
  });
}

// The work kept on the server for this frame, laid over it as one op, so undoing it is the frame
// as it opened. `entry` is the server's {source, layers}, as workOf sends them; a layer the set's
// layout no longer has is left out, as the server leaves it out of a save.
export async function restoreFrame(frame, entry) {
  const decode = async (url) => imageDataOf(await (await fetch(url)).blob());
  // A turned frame's source is the picture the page sent (model/transform.js), at its own size.
  const turned = entry.source && entry.source.op === "transform" ? await decode(entry.source.png) : null;
  const source = turned
    ? new Uint8ClampedArray(turned.data)
    : entry.source
    ? new Uint8ClampedArray((await imageDataOf(await api.edit.keyed(frame.index, entry.source.knobs))).data)
    : null;
  const layers = await Promise.all((entry.layers || []).map(async (l) => ({ ...l, data: layerData(l.kind, await decode(l.png)) })));
  recordSwap(frame, "kept work", (f) => {
    if (turned) {
      Object.assign(f, { width: turned.width, height: turned.height });
      setSource(f, source, { op: "transform" });
      for (const layer of f.layers) if (!KINDS[layer.kind].followsSource) layer.data = KINDS[layer.kind].initial(f);
    } else if (source) setSource(f, source, entry.source);
    for (const kept of layers) {
      const layer = layerOf(f, kept.id);
      if (layer && layer.kind === kept.kind) layer.data = kept.data;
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
// work is all undone. `versions` is what each was at, to mark kept once the server has them;
// `layout` is the set's when it changed since it was kept (else null), at `layoutVersion`.
export function dirtyWork(store) {
  const frames = {};
  const versions = new Map();
  store.frames.forEach((frame, index) => {
    if (frame.version === frame.kept) return;
    frames[index] = exportFrame(frame);
    versions.set(frame, frame.version);
  });
  const { layout } = store;
  const moved = layout.version !== layout.kept;
  return { frames, versions, layout: moved ? layoutWire(layout) : null, layoutVersion: layout.version };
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
