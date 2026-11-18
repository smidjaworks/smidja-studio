// A character's items (variations canvas 2026-11-17, C1): what it holds or wears, a SlotRow per one
// of the game's slots (item_parts.tsx), for a base and a variation alike. Each change is written at
// once (`/catalog/characters/items/save`). How an item sits is information: what a variation owes
// is said by its own sheets, never by its items.

import type { JSX } from "preact";
import { GoTo } from "../../ui/empty.js";
import { CatFold } from "./cat_fold.js";
import * as api from "../../lib/api.js";
import { useLibrary } from "./portrait.js";
import { SlotRow } from "./item_parts.js";
import type { SlotChange } from "./item_parts.js";
import type { Act, CatalogData, Character } from "./state.js";
import { t } from "../../lib/i18n.js";

type ItemsSectionProps = { data: CatalogData; character: Character; act: Act };

export function ItemsSection({ data, character, act }: ItemsSectionProps): JSX.Element {
  const { byId } = useLibrary();
  const save = (slotId: string, change: SlotChange) =>
    act(api.catalog.characters.item({ character_id: character.id, slot_id: slotId, ...change }),
      change.asset_id === null ? t("emptied the slot") : t("saved {name}'s items", { name: character.name }));
  const filled = data.item_slots.filter((slot) => character.items.some((held) => held.slot_id === slot.id)).length;
  const summary = data.item_slots.length ? t("{filled} of {slots} slots filled", { filled, slots: data.item_slots.length }) : t("no item slots");
  return (
    <CatFold id="items" isOpenAtFirst={false} title={t("items")} summary={summary}>
      <div class="cat-row">
        <span class="hint">{data.item_slots.length ? t("what it holds or wears, in each of the game's slots") : t("the game has no item slots yet")}</span>
        {!data.item_slots.length && <GoTo href="#/catalog/setup">{t("setup")}</GoTo>}</div>
      {data.item_slots.length > 0 && <div class="slot-rows">
        {data.item_slots.map((slot) => <SlotRow key={slot.id} data={data} slot={slot} held={character.items.find((held) => held.slot_id === slot.id)}
          byId={byId} onChange={(change) => save(slot.id, change)} />)}</div>}
    </CatFold>
  );
}
