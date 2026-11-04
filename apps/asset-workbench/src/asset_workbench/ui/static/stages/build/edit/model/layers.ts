// A frame's pictures: a read-only source (the original, or what a source operation such as the key
// made of it) and an ordered stack of layers over it, drawn bottom first. The server folds the same
// stack (sprite_workbench/layers.py); a layer kind is one entry in KINDS here and one there.
//
//   layer   { id, kind, data, visible, opacity }; `data` holds `channels` bytes a pixel
//   kind    { channels, initial(frame), isDefault(frame, layer), over(px, layer, i, j, o), followsSource }
//
// `over` lays one pixel of the layer onto `px` ([r, g, b, a] of what is under it, changed in
// place) at opacity `o`. A kind that `followsSource` starts again from a new source: a mask cut on
// the old source's edges means nothing on the new one.

import { alphaOf, isBlank, makeCanvas } from "../pixels.js";
import type { Frame, FrameWork, Layer, LayerKind, Pixels, Rect, SourceOp } from "./types.js";

// One channel; replaces the alpha of what is under it: what stays.
const mask: LayerKind = {
  channels: 1,
  followsSource: true,
  initial: (frame) => alphaOf(frame.source),
  isDefault: (frame, layer) => {
    const data = layer.data;
    const source = frame.source;
    for (let i = 0; i < data.length; i++) if (data[i] !== source[i * 4 + 3]) return false;
    return true;
  },
  over: (px, layer, i, j, o) => {
    px[3] = o >= 1 ? layer.data[i] : px[3] + (layer.data[i] - px[3]) * o;
  },
};

// RGBA, laid over what is under it: paint.
const pixels: LayerKind = {
  channels: 4,
  followsSource: false,
  initial: (frame) => new Uint8ClampedArray(frame.width * frame.height * 4),
  isDefault: (frame, layer) => isBlank(layer.data),
  over: (px, layer, i, j, o) => {
    const d = layer.data;
    const ap = d[j + 3];
    if (ap === 0) return;
    const sa = (ap / 255) * o;
    const ba = (px[3] / 255) * (1 - sa);
    const oa = sa + ba;
    px[0] = (d[j] * sa + px[0] * ba) / oa;
    px[1] = (d[j + 1] * sa + px[1] * ba) / oa;
    px[2] = (d[j + 2] * sa + px[2] * ba) / oa;
    px[3] = oa * 255;
  },
};

export const KINDS: Record<string, LayerKind> = { mask, pixels };

export function registerKind(name: string, kind: LayerKind): void {
  KINDS[name] = kind;
}

export function makeLayer(frame: Frame, id: string, kind: string): Layer {
  return { id, kind, data: KINDS[kind].initial(frame), visible: true, opacity: 1 };
}

export function layerOf(frame: Frame, id: string): Layer | null {
  return frame.layers.find((layer) => layer.id === id) || null;
}

const TINT = [226, 121, 63]; // the brand orange, for a mask shown on its own

// What `composite` reads of a frame: the stack, not the history.
type Composited = Pick<Frame, "width" | "source" | "layers">;
// What it writes into: an ImageData, or anything with its `data`.
type CompositeOut = { data: Uint8ClampedArray };

// One pixel of a layer shown on its own: a mask as a flat tint, so the checker shows through what
// is gone; pixels as they are.
function showAlone(d: Uint8ClampedArray, only: Layer, i: number, j: number): void {
  if (only.kind === "pixels") {
    d[j] = only.data[j];
    d[j + 1] = only.data[j + 1];
    d[j + 2] = only.data[j + 2];
    d[j + 3] = only.data[j + 3];
    return;
  }
  d[j] = TINT[0];
  d[j + 1] = TINT[1];
  d[j + 2] = TINT[2];
  d[j + 3] = only.data[i];
}

// One pixel of the source with every shown layer laid over it, written at `j`.
function stackAt(d: Uint8ClampedArray, source: Pixels, shown: Layer[], px: number[], i: number, j: number): void {
  px[0] = source[j];
  px[1] = source[j + 1];
  px[2] = source[j + 2];
  px[3] = source[j + 3];
  for (const layer of shown) KINDS[layer.kind].over(px, layer, i, j, layer.opacity);
  d[j] = px[0];
  d[j + 1] = px[1];
  d[j + 2] = px[2];
  d[j + 3] = px[3];
}

// The frame as it shows, drawn into `out` (ImageData) over `rect`. `view.only` names a layer to show
// on its own: a mask as a flat tint, so the checker shows through what is gone; pixels as they are.
export function composite(frame: Composited, out: CompositeOut, rect: Rect, view: { only?: string | null } = {}): void {
  const { width, source, layers } = frame;
  const d = out.data;
  const only = view.only ? layers.find((layer) => layer.id === view.only) || null : null;
  const shown = layers.filter((layer) => layer.visible && layer.opacity > 0);
  const px = [0, 0, 0, 0];
  for (let y = rect.y; y < rect.y + rect.h; y++) {
    for (let x = rect.x; x < rect.x + rect.w; x++) {
      const i = y * width + x;
      if (only) showAlone(d, only, i, i * 4);
      else stackAt(d, source, shown, px, i, i * 4);
    }
  }
}

// One layer as a PNG data URL; a mask's value goes in the alpha of white pixels.
export function layerPng(frame: Pick<Frame, "width" | "height">, layer: Pick<Layer, "kind" | "data">): string {
  const canvas = makeCanvas(frame.width, frame.height);
  const ctx = canvas.getContext("2d")!; // a 2d context is always there for a fresh canvas
  const image = ctx.createImageData(frame.width, frame.height);
  const d = image.data;
  if (KINDS[layer.kind].channels === 1) {
    for (let i = 0; i < layer.data.length; i++) {
      d[i * 4] = d[i * 4 + 1] = d[i * 4 + 2] = 255;
      d[i * 4 + 3] = layer.data[i];
    }
  } else {
    d.set(layer.data);
  }
  ctx.putImageData(image, 0, 0);
  return canvas.toDataURL("image/png");
}

// A layer's pixels from a PNG data URL, as `layerPng` wrote them.
export function layerData(kind: string, image: ImageData): Pixels {
  return KINDS[kind].channels === 1 ? alphaOf(image.data) : new Uint8ClampedArray(image.data);
}

// The source replaced (a key, or back to the original): layers that follow it start again.
export function setSource(frame: Frame, source: Pixels, op: SourceOp | null): void {
  frame.source = source;
  frame.sourceOp = op;
  for (const layer of frame.layers) {
    if (KINDS[layer.kind].followsSource) layer.data = KINDS[layer.kind].initial(frame);
  }
}

// The frame's work as the server takes it (sprite_workbench/layers.py): the source operation and
// every layer that differs from how it starts; null when there is nothing.
export function workOf(frame: Frame): FrameWork | null {
  const layers = frame.layers
    .filter((layer) => !KINDS[layer.kind].isDefault(frame, layer) || !layer.visible || layer.opacity < 1)
    .map((layer) => ({
      id: layer.id,
      kind: layer.kind,
      png: layerPng(frame, layer),
      ...(layer.visible ? {} : { visible: false }),
      ...(layer.opacity < 1 ? { opacity: layer.opacity } : {}),
    }));
  if (!frame.sourceOp && !layers.length) return null;
  return { source: sourceWire(frame), layers };
}

// The source operation as the server takes it: the key's knobs, or a turned frame as the picture
// itself (model/transform.ts), whose resampling only the page knows.
function sourceWire(frame: Frame): SourceOp | null {
  const op = frame.sourceOp;
  if (!op || op.op !== "transform") return op;
  return { op: "transform", png: layerPng(frame, { kind: "pixels", data: frame.source }) };
}

// The layers a tool works on, by role, so a tool names what it does rather than a layer: the cut
// is the mask that says what stays, the paint is the layer painted on; each is the frame's `active`
// layer when that is of its kind, else the topmost of the kind. `paints` is every pixels layer: the
// eraser takes a spot out of the whole frame, not only the layer in hand. The layers strip moves
// `active` (model/layout.ts); the tools follow.
export type Role = "cut" | "paint" | "paints";
export type RoleLayers = { cut: Layer; paint: Layer; paints: Layer[] };

// The layout keeps one mask and one pixels layer at least (layout.ts canRemove), so a cut and a
// paint are always there.
export const ROLES = {
  cut: (frame: Frame): Layer => chosen(frame, "mask"),
  paint: (frame: Frame): Layer => chosen(frame, "pixels"),
  paints: (frame: Frame): Layer[] => frame.layers.filter((layer) => layer.kind === "pixels"),
};

function chosen(frame: Frame, kind: string): Layer {
  const active = frame.active ? layerOf(frame, frame.active) : null;
  return active && active.kind === kind ? active : topmost(frame, kind)!; // the layout keeps one of each kind
}

function topmost(frame: Frame, kind: string): Layer | null {
  for (let k = frame.layers.length - 1; k >= 0; k--) if (frame.layers[k].kind === kind) return frame.layers[k];
  return null;
}

// The layer playing `role` on the frame.
export const layerFor = <R extends Role>(frame: Frame, role: R): RoleLayers[R] => ROLES[role](frame) as RoleLayers[R]; // ROLES[role] answers that role's own shape
