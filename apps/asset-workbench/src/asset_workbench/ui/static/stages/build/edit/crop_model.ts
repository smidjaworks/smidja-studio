// The crop dialog's state (crop_dialog.tsx; frame sets TODO canvas, C2): how the box is found, which
// frames are cropped, the room kept around the character, the box itself and what the frames become.
// The finding is the server's (POST /build/edit/crop/find: each frame's box and their union,
// sprite_workbench.crop); the box of several frames is the union of theirs, worked out here so a
// change of scope needs no new answer. A box is in the frames' own pixels, [x, y, w, h].

import { useState } from "../../../vendor/hooks.module.js";
import { clamp } from "../../../lib/format.js";
import { useAnswer } from "../../../lib/hooks.js";
import { useBanner } from "../../../ui/banner.js";
import { number } from "../../../ui/fields.js";
import * as buildApi from "../api.js";
import type { CropBox } from "../../../shared/turn_model.js";
import { ASK_WAIT_MS } from "../stage_hooks.js";

export type CropFind = "character" | "everything" | "own";
export type CropScope = "one" | "checked" | "every";
export type CropAfter = "keep" | "fit" | "centre";
// The most room around the box: frame-sizer's crop.py MAX_ROOM.
export const MAX_ROOM = 512;
export type PxBox = [number, number, number, number];
type Found = Schema<"CropFound">;

// The dialog asked for, on the frame it shows first.
export type CropAsk = { frame: number };

// The box holding every box given; null when none is.
export function unionOf(boxes: ReadonlyArray<ReadonlyArray<number> | null | undefined>): PxBox | null {
  const held = boxes.filter((box): box is number[] => !!box);
  if (!held.length) return null;
  const left = Math.min(...held.map((b) => b[0]));
  const top = Math.min(...held.map((b) => b[1]));
  const right = Math.max(...held.map((b) => b[0] + b[2]));
  const bottom = Math.max(...held.map((b) => b[1] + b[3]));
  return [left, top, right - left, bottom - top];
}

// "216×376 at 84, 4": the box as the dialog shows and takes it.
export const boxText = (box: PxBox | null): string => (box ? `${box[2]}×${box[3]} at ${box[0]}, ${box[1]}` : "");

// A typed box read back: "W×H at X, Y" (an x for the ×, any spaces); null when it does not read.
export function readBox(text: string): PxBox | null {
  const found = /^\s*(\d+)\s*[x×]\s*(\d+)\s*(?:at|@)?\s*(\d+)\s*,\s*(\d+)\s*$/i.exec(text);
  if (!found) return null;
  const [w, h, x, y] = found.slice(1).map(Number);
  return w >= 1 && h >= 1 ? [x, y, w, h] : null;
}

// A box in pixels as fractions of a frame of `cell`, and back, for the veil drawn over the picture.
export const toFraction = (box: ReadonlyArray<number>, cell: ReadonlyArray<number>): CropBox =>
  ({ x: box[0] / cell[0], y: box[1] / cell[1], w: box[2] / cell[0], h: box[3] / cell[1] });

export function toPixels(box: CropBox, cell: ReadonlyArray<number>): PxBox {
  const x = Math.max(0, Math.round(box.x * cell[0]));
  const y = Math.max(0, Math.round(box.y * cell[1]));
  return [x, y, clamp(Math.round(box.w * cell[0]), 1, cell[0] - x), clamp(Math.round(box.h * cell[1]), 1, cell[1] - y)];
}

// The frames a scope crops, by position: the frame shown, the checked, or every one.
export function scopeFrames(scope: CropScope, shown: number, checked: ReadonlyArray<number>, count: number): number[] {
  if (scope === "one") return [shown];
  if (scope === "checked") return [...checked].sort((a, b) => a - b);
  return [...Array(count).keys()];
}

type CropOpen = { first: number; checked: ReadonlyArray<number>; count: number; revision: string; hands: () => unknown };

// The knobs as the dialog opens: the checked frames when some are, else every frame; scaled back.
function useCropKnobs(first: number, checked: ReadonlyArray<number>) {
  const [find, setFind] = useState<CropFind>("character");
  const [scope, setScope] = useState<CropScope>(checked.length ? "checked" : "every");
  const [room, setRoom] = useState<number | string>(4);
  const [own, setOwn] = useState<PxBox | null>(null);
  const [after, setAfter] = useState<CropAfter>("fit");
  const [shown, setShown] = useState(first);
  // A box of one's own: dragged or typed, it is "your own box" from then on.
  const drawn = (box: PxBox) => { setOwn(box); setFind("own"); };
  return { find, setFind, scope, setScope, room, setRoom, own, drawn, after, setAfter, shown, setShown };
}

// What the dialog works from: the knobs, each frame's found box, the frames cropped and their box.
export function useCrop({ first, checked, count, revision, hands }: CropOpen) {
  const showBanner = useBanner();
  const knobs = useCropKnobs(first, checked);
  // The room the server can take: the field may still hold more, or part of a pixel.
  const roomPx = clamp(Math.round(number(knobs.room) ?? 0), 0, MAX_ROOM);
  // "your own box" keeps the character's boxes to draw the other frames' dashed.
  const asked = knobs.find === "everything" ? "everything" : "character";
  const [found] = useAnswer<Found>(() => buildApi.edit.cropFind({ frames: hands() as BodyOf<"findCropBox">["frames"], find: asked, room: roomPx, revision }),
    [asked, roomPx], { delay: ASK_WAIT_MS, onError: (error) => showBanner.error(error) });
  const frames = scopeFrames(knobs.scope, knobs.shown, checked, count);
  const box = knobs.find === "own" ? knobs.own : found ? unionOf(frames.map((at) => found.boxes[at])) : null;
  // Keep and the set's one size: only when every frame is cropped.
  const keepsSize = frames.length === count;
  const after = knobs.after === "keep" && !keepsSize ? "fit" : knobs.after;
  return { ...knobs, roomPx, found, frames, box, after, keepsSize };
}

export type Cropping = ReturnType<typeof useCrop>;

type Resample = Schema<"CropKnobs">["resample"];

// What the derive is sent: the box and what the frames become (scaled back by `resample`, edit's
// character resample), and the frames when not every one.
export function cropBody(crop: Cropping, count: number, resample: Resample): { op: "crop"; crop: Schema<"CropKnobs">; indices?: number[] } {
  const find = crop.find === "own" ? "character" : crop.find;
  const body = { op: "crop" as const, crop: { box: crop.box, after: crop.after, resample, find, room: crop.roomPx } };
  return crop.frames.length === count ? body : { ...body, indices: crop.frames };
}
