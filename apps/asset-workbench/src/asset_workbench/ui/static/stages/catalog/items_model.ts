// What characters hold, as the page reads it from the catalog (docs/spec/catalog.md, Variations and
// items): which assets an empty slot offers, who holds an item, and the line a slot's hint says.
// Pure: the views are item_parts.tsx and item_fields.tsx.

import type { CatalogAsset, CatalogData, Character, CharacterItem, ItemSlot } from "./state.js";
import { t } from "../../lib/i18n.js";

export type How = CharacterItem["how"];
export type Layer = CharacterItem["layer"];

// The asset types under a slot's own type (Weapon and what is filed under it), the type itself too.
function typesUnder(data: CatalogData, typeId: string | null): Set<string> {
  const found = new Set<string>(typeId ? [typeId] : []);
  for (let grew = true; grew;) {
    grew = false;
    for (const kind of data.asset_types) {
      if (kind.parent_id && found.has(kind.parent_id) && !found.has(kind.id)) { found.add(kind.id); grew = true; }
    }
  }
  return found;
}

// The items a slot offers: those whose usual slot it is, or filed under its type; every asset
// when the slot names no type.
export function itemsFor(data: CatalogData, slot: ItemSlot): CatalogAsset[] {
  if (!slot.type_id) return data.assets;
  const types = typesUnder(data, slot.type_id);
  return data.assets.filter((asset) => asset.slot_id === slot.id || (asset.type_id && types.has(asset.type_id)));
}

// Every character (a base or a variation) holding an asset, and the slot it is in.
export type Holder = { character: Character; slot: string };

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
