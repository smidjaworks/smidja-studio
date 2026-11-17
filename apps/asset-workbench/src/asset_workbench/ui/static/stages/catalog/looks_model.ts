// A character's looks, as the page reads them from the catalog (docs/spec/catalog.md, Looks and
// items): hers in order, what each holds, which assets an empty slot offers, who holds an item,
// and the words a look's row and a slot's hint say. Pure: the views are looks.tsx and look_parts.tsx.

import type { CatalogAsset, CatalogData, CharacterLook, ItemSlot, LookSlot } from "./state.js";
import { t, tn } from "../../lib/i18n.js";

export type How = LookSlot["how"];
export type Layer = LookSlot["layer"];

export const looksOf = (data: CatalogData, characterId: string): CharacterLook[] =>
  data.looks.filter((look) => look.character_id === characterId);

// "a new look", then "a new look 2", ...: a name none of hers has, so its slug is free too.
export function freshName(looks: CharacterLook[]): string {
  const base = t("a new look");
  const taken = new Set(looks.map((look) => look.name));
  let name = base;
  for (let n = 2; taken.has(name); n++) name = `${base} ${n}`;
  return name;
}

export const filledIn =(look: CharacterLook, slotId: string): LookSlot | undefined =>
  look.slots.find((held) => held.slot_id === slotId);

// Whether her animations are drawn again for the look: something it holds is drawn in.
export const isDrawn = (look: CharacterLook): boolean => look.slots.some((held) => held.how === "drawn_in");

// "1 attached · 1 drawn in", or "nothing held".
export function heldText(look: CharacterLook): string {
  const attached = look.slots.filter((held) => held.how === "attached").length;
  return countsText(attached, look.slots.length - attached);
}

// The same, from the counts (a look's row of the matrix).
export function countsText(attached: number, drawn: number): string {
  const parts = [attached && tn(attached, "{n} attached", "{n} attached"), drawn && tn(drawn, "{n} drawn in", "{n} drawn in")];
  return parts.filter(Boolean).join(" · ") || t("nothing held");
}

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

// Every look holding an asset: its character, the look and the slot.
export type Holder = { look: CharacterLook; name: string; slot: string };

export function holdersOf(data: CatalogData, assetId: string): Holder[] {
  const nameOf = (id: string) => data.characters.find((c) => c.id === id)?.name ?? "";
  const slotName = (id: string) => data.item_slots.find((s) => s.id === id)?.name ?? "";
  return data.looks.flatMap((look) => look.slots.filter((held) => held.asset_id === assetId)
    .map((held) => ({ look, name: nameOf(look.character_id), slot: slotName(held.slot_id) })));
}

// The line under a filled slot: what attached or drawn in costs.
export function slotHint(slot: ItemSlot, how: How): string {
  if (how === "drawn_in") return t("drawn into her own frames: the animations below are made again");
  return slot.point ? t("rides the {point} point of every animation: no new frames", { point: slot.point }) : t("rides every animation: no new frames");
}

export const slotNamed = (data: CatalogData, slotId: string | null | undefined): ItemSlot | undefined =>
  data.item_slots.find((s) => s.id === slotId);
