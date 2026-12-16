// What a picture's sides work out apart from drawing (picture_sides.tsx): where each stands on the
// grid, what is shown of it, and what is asked of the pipeline for the ones chosen. The words and
// the tags are change view's (shared/rotate_model.ts), so both ask the same.

import { OTHER } from "../../shared/rotate_model.js";
import type { AskedSide } from "../../shared/rotate_model.js";
import { viewOf, viewText } from "../../shared/views.js";
import type { Side } from "../../shared/views.js";
import type { Entry } from "./assets_model.js";
import type { Coming } from "./beside.js";

export type PicturePageData = Answer<"getPicturePage">;
export type SideId = Side | typeof OTHER;

// As seen from above: the back at the top, the front in the middle, and a view in one's own words
// under it.
export const PLACES: ReadonlyArray<SideId> = [
  "back_left", "back", "back_right", "left", "front", "right", "front_left", OTHER, "front_right",
];

const MIRROR: Partial<Record<SideId, Side>> = {
  left: "right", right: "left", front_left: "front_right", front_right: "front_left", back_left: "back_right", back_right: "back_left",
};

// What is asked while the picture is open: the sides chosen, the words for one side alone, the
// view described, and what is added to them all.
export type SidesDraft = { chosen: SideId[]; words: Record<string, string>; extra: string };
export const NO_DRAFT: SidesDraft = { chosen: [], words: {}, extra: "" };

// The side the picture itself faces: as was said, else the front.
export function facesOf(page: PicturePageData): Side {
  const facing = Object.entries(page.sides).find(([, side]) => side.chosen === page.picture.id);
  return (facing?.[0] as Side | undefined) ?? "front";
}

// One place of the grid: its takes, the one shown (the one chosen, else the newest), and what is
// on its way to it.
export type SideState = { id: SideId; isOwn: boolean; takes: Entry[]; shown: Entry | null; coming: Coming[] };

export function sideState(page: PicturePageData, id: SideId, coming: ReadonlyArray<Coming>): SideState {
  if (id !== OTHER && facesOf(page) === id) return { id, isOwn: true, takes: [], shown: page.picture, coming: [] };
  const side = id === OTHER ? { chosen: null, takes: page.others } : page.sides[id];
  const takes = side?.takes ?? [];
  return { id, isOwn: false, takes, shown: takes.find((take) => take.id === side?.chosen) ?? takes[takes.length - 1] ?? null,
    coming: coming.filter((one) => one.side === id) };
}

// The picture that would show `id` flipped left to right: what its opposite shows; null without one.
export function mirrorOf(page: PicturePageData, id: SideId): Entry | null {
  const opposite = MIRROR[id];
  return opposite ? sideState(page, opposite, []).shown : null;
}

// How many sides there is a picture of, besides the one it is.
export const countSides = (page: PicturePageData): number =>
  PLACES.filter((id) => { const { isOwn, takes } = sideState(page, id, []); return !isOwn && takes.length > 0; }).length;

// What one side asks: its own words, else its view in the game's camera, and what is added to all.
// A view in one's own words asks nothing until it has them.
function wordsFor(draft: SidesDraft, id: SideId, camera: string): string {
  const own = (draft.words[id] ?? "").trim();
  if (id === OTHER) return own && viewText(own, undefined, camera);
  return own || viewText(viewOf(id), undefined, camera);
}

export function askedOf(draft: SidesDraft, ids: ReadonlyArray<SideId>, camera: string): AskedSide[] {
  const extra = draft.extra.trim();
  return ids.map((id) => ({ id, instruction: wordsFor(draft, id, camera) })).filter((side) => side.instruction)
    .map((side) => (extra ? { ...side, instruction: `${side.instruction}, ${extra}` } : side));
}

export function toggled(draft: SidesDraft, id: SideId): SidesDraft {
  const isOn = draft.chosen.includes(id);
  return { ...draft, chosen: isOn ? draft.chosen.filter((one) => one !== id) : PLACES.filter((one) => one === id || draft.chosen.includes(one)) };
}
