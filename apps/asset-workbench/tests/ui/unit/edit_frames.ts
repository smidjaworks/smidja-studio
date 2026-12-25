// Frames for the edit model's tests: small ones, of noise or of one colour, laid out as a set's.

import { startHistory, layersNow, recordPatch } from "../../../src/asset_workbench/ui/static/stages/build/edit/model/history.js";
import { composite, layerOf, makeLayer } from "../../../src/asset_workbench/ui/static/stages/build/edit/model/layers.js";
import { conform, defaultLayout, doLayout, mergedData, slotOf } from "../../../src/asset_workbench/ui/static/stages/build/edit/model/layout.js";
import type { Frame, Layer, Layout, MergedData, Pixels, Slot } from "../../../src/asset_workbench/ui/static/stages/build/edit/model/types.js";

export type Rgba = [number, number, number, number];
export const RED: Rgba = [255, 0, 0, 255];
export const BLUE: Rgba = [0, 0, 255, 255];
export const GREEN: Rgba = [0, 255, 0, 255];

// The same bytes on every run, from a small generator of its own.
export function noise(seed: number): (length: number) => Pixels {
  let last = seed;
  return (length) => Uint8ClampedArray.from({ length }, () => (last = (last * 16807) % 2147483647) % 256);
}

// A frame just opened: `source` as its original, no layers yet.
export function openedFrame(width: number, height: number, source: Pixels, index = 0): Frame {
  const frame: Frame = {
    index, width, height, orig: source.slice(), origSize: { width, height }, source, sourceOp: null,
    layers: [], active: null, ops: [], cursor: 0, version: 0, kept: 0, thumb: null,
  };
  startHistory(frame);
  return frame;
}

// A frame of noise with a noisy mask and a noisy paint layer; every `clearEach`th painted pixel is clear.
export function noisyFrame(width: number, height: number, fill: (length: number) => Pixels, clearEach = 0): Frame {
  const count = width * height;
  const frame = openedFrame(width, height, fill(count * 4));
  frame.layers = [makeLayer(frame, "mask", "mask"), makeLayer(frame, "paint", "pixels")];
  held(frame, "mask").data = fill(count);
  const paint = fill(count * 4);
  if (clearEach) for (let i = 0; i < count; i += clearEach) paint[i * 4 + 3] = 0;
  held(frame, "paint").data = paint;
  return frame;
}

// The frame's layer `id`, which the test knows is there.
export function held(frame: Frame, id: string): Layer {
  const layer = layerOf(frame, id);
  if (!layer) throw new Error(`the frame has no layer ${id}`);
  return layer;
}

export const bytesOf = (frame: Frame, id: string): number[] => Array.from(held(frame, id).data);

// The frame as it shows, a byte a channel.
export function drawn(frame: Frame, only: string | null = null): number[] {
  const out = { data: new Uint8ClampedArray(frame.width * frame.height * 4) };
  composite(frame, out, { x: 0, y: 0, w: frame.width, h: frame.height }, { only });
  return Array.from(out.data);
}

export const slot = (id: string, kind: Slot["kind"] = "pixels"): Slot => ({ id, kind, name: id, visible: true, opacity: 1 });

export type FrameSet = { layout: Layout; frames: Map<number, Frame> };

// A set of grey 2 x 1 frames under the layout every set starts with.
export function setOf(count: number): FrameSet {
  const layout = defaultLayout();
  const frames = new Map(Array.from({ length: count }, (_, index) => [index, openedFrame(2, 1, new Uint8ClampedArray([9, 9, 9, 255, 9, 9, 9, 255]), index)]));
  frames.forEach((frame) => conform(frame, layout));
  return { layout, frames };
}

export function frameAt({ frames }: FrameSet, index: number): Frame {
  const frame = frames.get(index);
  if (!frame) throw new Error(`the set has no frame ${index}`);
  return frame;
}

export function addLayer({ layout, frames }: FrameSet, added: Slot, at = layout.layers.length): void {
  doLayout(layout, frames, { type: "add", label: "new layer", slot: added, at, data: null });
}

// The layer `upper` merged down onto the one under it, on every frame, as the layers strip does.
export function mergeDown({ layout, frames }: FrameSet, upper: string): void {
  const at = layout.layers.findIndex((each) => each.id === upper);
  const lower = layout.layers[at - 1].id;
  const data = new Map<number, MergedData>();
  frames.forEach((frame, index) => {
    const [up, low] = [held(frame, upper), held(frame, lower)];
    data.set(index, { upper: up.data.slice(), lowerBefore: low.data.slice(), lowerAfter: mergedData(up, low) });
  });
  doLayout(layout, frames, { type: "merge", label: "merge", upper: { ...slotOf(layout, upper) as Slot }, at, lower, data });
}

// One pixel painted at `x` of the top row, as a stroke: a patch of that pixel.
export function stroke(frame: Frame, id: string, x: number, colour: Rgba): void {
  const before = layersNow(frame, [id]);
  held(frame, id).data.set(colour, x * 4);
  recordPatch(frame, "pencil", [id], { x, y: 0, w: 1, h: 1 }, before);
}
