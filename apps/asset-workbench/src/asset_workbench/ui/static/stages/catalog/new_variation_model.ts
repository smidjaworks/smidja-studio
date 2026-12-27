// What the new-variation dialog (new_variation.tsx; variations canvas 2026-11-17, N1) reads and
// says, apart from drawing it: the ways a variation can start, the types the base requires (each
// can be the variation's own from the start), her picture and the items' pictures as the edit
// dialog takes them, the presets, and the words of its two renders. Pure but for the words.

import { modelPrompt } from "../../lib/model_prompts.js";
import { t, tn, w } from "../../lib/i18n.js";
import { LOOK } from "../../shared/edit_modes.js";
import type { EditMode, EditPicture } from "../../shared/edit_modes.js";
import { linkThumb } from "./portrait.js";
import type { LibraryById, LinkLike } from "./portrait.js";
import type { AnimType, CatalogAsset, CatalogData, Character } from "./state.js";

// The dialog's kind among the dialog sessions: one session per base, keyed by its id.
export const VARIATION = "variation";

// her picture through the edit pipeline; a picture already kept, no render; her picture with an
// item's; or recolour, which makes the variation itself.
export type Start = "her" | "have" | "items" | "recolour";
export const STARTS: ReadonlyArray<[Start, string]> = [
  ["her", w("her picture")], ["have", w("a picture I have")], ["items", w("items")], ["recolour", w("a recolour")],
];
// The ways that put a render on the line.
export const renders = (start: Start): boolean => start === "her" || start === "items";

// What a render was asked with. Kept over a reload, so one asked before the way and the item were
// kept too has neither.
export type Asked = { instruction: string; total: number; start?: Start; itemId?: string };

// What a way's words are kept by: the way, and the item they are said with.
export const wordsKeyOf = (start: Start, itemId: string): string => start + (start === "items" ? itemId : "");

// The form as it was when it asked `asked`, for a render that failed.
export const askedAgain = ({ start = "her", itemId = "", instruction }: Asked): { start: Start; itemId: string; words: Record<string, string> } =>
  ({ start, itemId, words: { [wordsKeyOf(start, itemId)]: instruction } });

// What the base requires: its template's types, without those it does not need, with those added.
export function requiredTypes(data: CatalogData, base: Character): AnimType[] {
  const template = data.templates.find((one) => one.id === base.template_id);
  const extras = base.extras || {};
  const ids = (template ? template.anim_type_ids : []).filter((id) => extras[id] !== "remove");
  for (const [id, mode] of Object.entries(extras)) if (mode === "add" && !ids.includes(id)) ids.push(id);
  return ids.flatMap((id) => data.anim_types.filter((type) => type.id === id));
}

// A link as a picture the edit dialog takes: a library entry's, else none.
export function asPicture(link: LinkLike | null | undefined, byId: LibraryById, label: string): EditPicture | null {
  if (!link || link.kind !== "library" || !byId.get(link.ref)) return null;
  return { key: "library:" + link.ref, library: link.ref, thumb: linkThumb(link, byId, 320), label };
}

// An item that has a picture, and the slot it usually goes in (named in the instruction).
export type ItemPicture = { asset: CatalogAsset; picture: EditPicture; slot: string };

export function itemPictures(data: CatalogData, byId: LibraryById): ItemPicture[] {
  return data.assets.flatMap((asset) => {
    const picture = asPicture(asset.source, byId, asset.name);
    const slot = data.item_slots.find((one) => one.id === asset.slot_id)?.name ?? t("hand");
    return picture ? [{ asset, picture, slot }] : [];
  });
}

// Words added to her picture's prompt, and the name each suggests for the variation.
export const VARIATION_PRESETS = [
  { label: w("fire form"), prompt: "variation.fire_form", name: w("Fire form") },
  { label: w("spirit form"), prompt: "variation.spirit_form", name: w("Spirit form") },
  { label: w("crystal form"), prompt: "variation.crystal_form", name: w("Crystal form") },
  { label: w("winter coat"), prompt: "variation.winter_coat", name: w("Winter coat") },
  { label: w("battle-worn"), prompt: "variation.battle_worn", name: w("Battle-worn") },
  { label: w("younger"), prompt: "variation.younger", name: w("Younger") },
];

// The instruction items start from: the variation's name, and the item in picture 2 in its slot.
export const itemsText = (name: string, slot: string): string =>
  modelPrompt("look.instruction", { name, items: modelPrompt("look.item", { n: 2, slot }) });

const kept = (): string => t("the first becomes the variation's picture; all wait in assets");
const launched = (total: number): string => tn(total, "rendering {n} picture of the variation. Carry on; it is followed in the title bar.",
  "rendering {n} pictures of the variation. Carry on; they are followed in the title bar.");
const failed = (why: string): string => t("the variation's picture failed: {why}", { why });
export const variationTitle = (name: string): string => t("a new variation · {name}", { name });
const jobOf = (pictures: ReadonlyArray<EditPicture>): string => variationTitle(pictures[0]?.label || "");

// her picture: her own prompt, changed where the variation differs (a variant's box).
export const HER_MODE: EditMode = {
  kind: VARIATION, isVariant: true, tag: "variation", title: jobOf, kept,
  go: (total) => t("render {n}", { n: total }), notReady: () => t("choose a pipeline, a name and write the prompt"),
  job: jobOf, launched, failed,
};

// items: her picture and the item's, as one set, with an instruction (a look's picture once was).
export const ITEMS_MODE: EditMode = { ...HER_MODE, kind: LOOK, isVariant: false, notReady: () => t("choose a pipeline, a name and an item") };

// The bar (variation_bar.tsx): her picture and one sentence of how the variation differs, said as a
// change the edit pipeline makes, not her prompt rewritten.
export const BAR_MODE: EditMode = { ...HER_MODE, isVariant: false, notReady: () => t("say how the variation differs") };

// The variation's name, from the words: their first part, three words at most, capitalised
// ("made of embers, glowing cracks" is "Made of embers"). It is renamed in its details.
export function nameFrom(words: string): string {
  const first = words.split(/[,.;:\n]/)[0].trim().split(/\s+/).filter(Boolean).slice(0, 3).join(" ").slice(0, 40);
  return first ? first[0].toUpperCase() + first.slice(1) : "";
}
