// What characters hold, as the page reads it from the catalog (docs/spec/catalog.md, Variations and
// items): which assets an empty slot offers, who holds an item, and the line a slot's hint says.
// Pure: the views are item_parts.tsx and item_fields.tsx.

import type { CatalogAsset, CatalogData, Character, CharacterItem, ItemSlot } from "./state.js";
import { t } from "../../lib/i18n.js";

export type How = CharacterItem["how"];
export type Layer = CharacterItem["layer"];

// A slot's items are attached or drawn in, and drawn in front of the character or behind.
export const HOW_CHOICES: [How, string][] = [["attached", t("attached")], ["drawn_in", t("drawn in")]];
export const LAYER_CHOICES: [Layer, string][] = [["front", t("in front")], ["behind", t("behind")]];

// An asset type and everything filed under it (Weapon, its swords, their daggers); none for no type.
export function typesUnder(types: ReadonlyArray<Schema<"AssetType">>, id: string | null): Set<string | null> {
  const found = new Set<string | null>(id ? [id] : []);
  for (let isGrowing = true; isGrowing;) {
    isGrowing = false;
    for (const type of types) {
      if (type.parent_id && found.has(type.parent_id) && !found.has(type.id)) { found.add(type.id); isGrowing = true; }
    }
  }
  return found;
}

// The items a slot offers: those whose usual slot it is, or filed under its type; every asset
// when the slot names no type.
export function itemsFor(data: CatalogData, slot: ItemSlot): CatalogAsset[] {
  if (!slot.type_id) return data.assets;
  const types = typesUnder(data.asset_types, slot.type_id);
  return data.assets.filter((asset) => asset.slot_id === slot.id || (asset.type_id && types.has(asset.type_id)));
}

// Every character (a base or a variation) holding an asset, and the slot it is in.
type Holder = { character: Character; slot: string };

export function holdersOf(data: CatalogData, assetId: string): Holder[] {
  const slotName = (id: string) => data.item_slots.find((s) => s.id === id)?.name ?? "";
  return data.characters.flatMap((character) => character.items.filter((held) => held.asset_id === assetId)
    .map((held) => ({ character, slot: slotName(held.slot_id) })));
}

// The line under a filled slot: what attached or drawn in costs.
export function slotHint(slot: ItemSlot, how: How): string {
  if (how === "drawn_in") return t("drawn into her own frames: the animations below are made again");
  return slot.point ? t("rides the {point} point of every animation: no new frames", { point: slot.point }) : t("rides every animation: no new frames");
}

export const slotNamed = (data: CatalogData, slotId: string | null | undefined): ItemSlot | undefined =>
  data.item_slots.find((s) => s.id === slotId);
