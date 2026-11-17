// A character's item parts (docs/design/components.md): ItemChip, an item it holds (its picture,
// its name, a way to take it out), and SlotRow, one of the game's slots: its name, the item in it
// or a box to pick one, attached or drawn in (an outfit only drawn in), front or behind while
// attached, and what that costs.
// TODO(variations): laid out again by the variations spec's page section (the looks view is gone).

import type { JSX } from "preact";
import { Segmented } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { IconX } from "../../ui/icons.js";
import { Avatar } from "../../shared/catalog_status.js";
import { linkThumb } from "./portrait.js";
import type { LibraryById } from "./portrait.js";
import { itemsFor, slotHint } from "./items_model.js";
import type { How, Layer } from "./items_model.js";
import type { CatalogAsset, CatalogData, CharacterItem, ItemSlot } from "./state.js";
import { t } from "../../lib/i18n.js";

type ItemChipProps = { asset: CatalogAsset; byId: LibraryById; detail?: string; onRemove?: () => void };

// An item: its picture and name, the line beneath, and × to take it out of where it is.
export function ItemChip({ asset, byId, detail, onRemove }: ItemChipProps): JSX.Element {
  return (
    <span class="item-chip">
      <Avatar name={asset.name} size="s" src={linkThumb(asset.source, byId, 64)} />
      <span class="grow"><b>{asset.name}</b>{detail && <span class="hint">{detail}</span>}</span>
      {onRemove && <button type="button" class="icon-btn" aria-label={t("take {name} out", { name: asset.name })}
        title={t("take {name} out", { name: asset.name })} onClick={onRemove}><IconX size="sm" /></button>}
    </span>
  );
}

export type SlotChange = { asset_id?: string | null; how?: How; layer?: Layer };

type SlotRowProps = { data: CatalogData; slot: ItemSlot; held: CharacterItem | undefined; byId: LibraryById; onChange: (change: SlotChange) => void };

export function SlotRow({ data, slot, held, byId, onChange }: SlotRowProps): JSX.Element {
  const item = held ? data.assets.find((a) => a.id === held.asset_id) : undefined;
  return (
    <div class="slot-row">
      <span class="slot-name">{slot.name}</span>
      <span class="grow">{item && held
        ? <ItemChip asset={item} byId={byId} detail={slotHint(slot, held.how)} onRemove={() => onChange({ asset_id: null })} />
        : <SlotPick data={data} slot={slot} onPick={(id) => onChange({ asset_id: id })} />}</span>
      {held && <SlotHow slot={slot} held={held} onChange={onChange} />}
    </div>
  );
}

function SlotPick({ data, slot, onPick }: { data: CatalogData; slot: ItemSlot; onPick: (id: string) => void }): JSX.Element {
  const options = itemsFor(data, slot).map((asset) => ({ value: asset.id, label: asset.name }));
  return <SelectBox value="" label={t("an item for {slot}", { slot: slot.name })} placeholder={t("pick an item…")}
    options={[{ value: "", label: t("pick an item…") }, ...options]} onChange={(event) => { const id = String(event.currentTarget.value); if (id) onPick(id); }} />;
}

// Attached or drawn in (an outfit is only drawn in), and front or behind while attached.
function SlotHow({ slot, held, onChange }: { slot: ItemSlot; held: CharacterItem; onChange: (change: SlotChange) => void }): JSX.Element {
  const hows: [How, string][] = [["attached", t("attached")], ["drawn_in", t("drawn in")]];
  const layers: [Layer, string][] = [["front", t("in front")], ["behind", t("behind")]];
  return (
    <span class="slot-how">
      {held.how === "attached" && <Segmented label={t("drawn in front of her or behind")} value={held.layer} options={layers}
        onChange={(layer: Layer) => onChange({ layer })} />}
      <Segmented label={t("attached or drawn in")} value={held.how} disabled={slot.drawn_only}
        options={slot.drawn_only ? [hows[1]] : hows} onChange={(how: How) => onChange({ how })} />
    </span>
  );
}
