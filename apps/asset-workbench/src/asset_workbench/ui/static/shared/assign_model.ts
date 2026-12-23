// What the assign dialog (assign_dialog.tsx) reads from the catalog, apart from drawing: the
// directions a count means, whose slots an owner has, which of them already point elsewhere, and
// who else uses a sheet's animation.

import { directionText, statusMeta } from "./catalog_status.js";

type CatalogAnswer = Answer<"getCatalog">;
// The parts of the catalog the dialog reads (empty lists until it is read).
export type AssignCatalog = Pick<CatalogAnswer, "characters" | "assets" | "anim_types" | "animations">;
export type Slot = CatalogAnswer["animations"][number];
export type SheetAnimation = Answer<"getCatalogSheetAnimations">["animations"][number];
// Whose slots: a character's or an asset's.
export type Owner = { character_id: string; asset_id?: undefined } | { asset_id: string; character_id?: undefined };
// A library entry being assigned: a sheet, or an animation file.
export type AssignEntry = { id: string; kind?: string; label?: string; count?: number; file?: string; [field: string]: unknown };

export const EMPTY_CATALOG: AssignCatalog = { characters: [], assets: [], anim_types: [], animations: [] };

// Frames per second of one pass of a sheet animation.
export const fpsOf = (animation: SheetAnimation): number | string =>
  (animation.ms ? Math.max(1, Math.round((animation.count * 1000) / animation.ms)) : "?");

// The names a direction count means, in compass order (the server's vocab.DIRECTIONS).
const DIRECTIONS: Record<number, string[]> = {
  1: [""],
  2: ["left", "right"],
  4: ["up", "right", "down", "left"],
  8: ["up", "up_right", "right", "down_right", "down", "down_left", "left", "up_left"],
};
export const directionsOf = (count: number | null | undefined): string[] => DIRECTIONS[count ?? 1] || [""];
// The direction a sprite faces when one facing the other way is drawn mirrored (up and down have none).
export const MIRROR: Record<string, string> = {
  left: "right", right: "left", up_left: "up_right", up_right: "up_left", down_left: "down_right", down_right: "down_left",
};

export const ownerKey = (owner: Partial<Owner> | null): string =>
  (owner?.character_id ? "c:" + owner.character_id : owner?.asset_id ? "a:" + owner.asset_id : "");
export const ownerOf = (key: string): Owner | null =>
  (key.startsWith("c:") ? { character_id: key.slice(2) } : key.startsWith("a:") ? { asset_id: key.slice(2) } : null);

// The owner's slots of one anim type.
export const slotsOf = (catalog: AssignCatalog, typeId: string, owner: Owner | null): Slot[] =>
  catalog.animations.filter((slot) => slot.anim_type_id === typeId
    && (owner?.character_id ? slot.character_id === owner.character_id : slot.asset_id === owner?.asset_id));

// How far the owner's slots of an anim type have got, or "missing".
export function statusOf(catalog: AssignCatalog, typeId: string, owner: Owner | null): string {
  const own = slotsOf(catalog, typeId, owner);
  return statusMeta(own.length ? own[0].status : "missing").label;
}

// The slots of the directions asked that already point at another file, or another animation of the sheet.
export function takenSlots(slots: Slot[], directions: string[], field: "sheet_ref" | "anim_ref", entryId: string | undefined,
  animation: SheetAnimation | null): Slot[] {
  return slots.filter((slot) => directions.includes(slot.direction) && slot[field]
    && (slot[field] !== entryId || (animation && slot.anim_name && slot.anim_name !== animation.name)));
}

// The slots that are the animation `name` of the sheet `entryId`, each said by its owner, anim
// type and direction: "Fox › walk left", ….
export function slotsNaming(catalog: AssignCatalog, entryId: string, name: string): string[] {
  return catalog.animations.filter((slot) => slot.sheet_ref === entryId && slot.anim_name === name)
    .map((slot) => {
      const by = catalog.characters.find((one) => one.id === slot.character_id) || catalog.assets.find((one) => one.id === slot.asset_id);
      const kind = catalog.anim_types.find((one) => one.id === slot.anim_type_id);
      return `${by?.name || "?"} › ${kind?.name || "?"}${slot.direction ? " " + directionText(slot.direction) : ""}`;
    });
}

// Who else is this sheet animation already.
export const usedByOf = (catalog: AssignCatalog, entryId: string, animation: SheetAnimation | null): string[] =>
  (animation ? slotsNaming(catalog, entryId, animation.name) : []);
