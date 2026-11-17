// An item's part of an asset's drawer (looks canvas 2026-11-17, L2): its picture with the grip (where
// a hand holds it, dragged on the picture; it meets the hand point placed in edit's anchors), the
// slot it is held in or worn on, whether it is usually attached or drawn in and in front of her or
// behind, who holds it (a character · look chip each) and give it to… a look of anyone's.

import type { JSX } from "preact";
import { useRef } from "../../vendor/hooks.module.js";
import { Segmented } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { Chip } from "../../ui/chip.js";
import { MenuButton } from "../../ui/menus.js";
import { Thumb } from "../../shared/thumb.js";
import * as api from "../../lib/api.js";
import { Field } from "./fields.js";
import { linkThumb, useLibrary } from "./portrait.js";
import { holdersOf, slotNamed } from "./looks_model.js";
import type { How, Layer } from "./looks_model.js";
import type { Act, CatalogAsset, CatalogData } from "./state.js";
import { t } from "../../lib/i18n.js";

export type Grip = { x: number; y: number };
// What an item's drawer holds of it, saved with the asset.
export type ItemDraft = { grip: Grip | null; slot_id: string | null; usually: How | null; layer: Layer | null };

export const itemDraft = (asset: CatalogAsset | undefined): ItemDraft =>
  ({ grip: asset?.grip ?? null, slot_id: asset?.slot_id ?? null, usually: asset?.usually ?? null, layer: asset?.layer ?? null });

type ItemFieldsProps = { data: CatalogData; asset: CatalogAsset | undefined; draft: ItemDraft; set: (change: Partial<ItemDraft>) => void; act: Act };

export function ItemFields({ data, asset, draft, set, act }: ItemFieldsProps): JSX.Element {
  const slot = slotNamed(data, draft.slot_id);
  const slots = [{ value: "", label: t("no slot") }, ...data.item_slots.map((s) => ({ value: s.id, label: s.name }))];
  return (
    <>
      {asset?.source && <GripPicture asset={asset} grip={draft.grip} onGrip={(grip) => set({ grip })} />}
      <Field label={t("held in / worn on")}>
        <SelectBox label={t("held in / worn on")} value={draft.slot_id ?? ""} options={slots} onChange={(e) => set({ slot_id: e.currentTarget.value || null })} /></Field>
      <div class="cat-grid2">
        <Field label={t("usually")}>
          <Segmented label={t("usually")} value={slot?.drawn_only ? "drawn_in" : draft.usually ?? "attached"} disabled={!!slot?.drawn_only}
            options={[["attached", t("attached")], ["drawn_in", t("drawn in")]]} onChange={(usually: How) => set({ usually })} /></Field>
        <Field label={t("layer")}>
          <Segmented label={t("layer")} value={draft.layer ?? slot?.layer ?? "front"}
            options={[["front", t("in front")], ["behind", t("behind")]]} onChange={(layer: Layer) => set({ layer })} /></Field>
      </div>
      {asset && <Holders data={data} asset={asset} slotId={draft.slot_id} act={act} />}
    </>
  );
}

type GripPictureProps = { asset: CatalogAsset; grip: Grip | null; onGrip: (grip: Grip) => void };

// The item's picture; pressing or dragging on it puts the grip there.
function GripPicture({ asset, grip, onGrip }: GripPictureProps): JSX.Element {
  const { byId } = useLibrary();
  const box = useRef<HTMLDivElement | null>(null);
  const place = (event: PointerEvent) => {
    const rect = box.current?.getBoundingClientRect();
    if (!rect || !rect.width || !rect.height) return;
    const at = (value: number) => Math.round(Math.min(1, Math.max(0, value)) * 1000) / 1000;
    onGrip({ x: at((event.clientX - rect.left) / rect.width), y: at((event.clientY - rect.top) / rect.height) });
  };
  return (
    <Field label={t("grip")} hint={t("where a hand holds it: drag it on the picture")}>
      <div class="grip-pic" ref={box} onPointerDown={(e) => { box.current?.setPointerCapture(e.pointerId); place(e); }}
        onPointerMove={(e) => { if (e.buttons) place(e); }}>
        <Thumb src={linkThumb(asset.source, byId, 480)} w={480} alt={asset.name} lazy={false} draggable={false} />
        {grip && <span class="grip-mark" style={{ left: `${grip.x * 100}%`, top: `${grip.y * 100}%` }}><span class="grip-tag">{t("grip")}</span></span>}
      </div>
    </Field>
  );
}

type HoldersProps = { data: CatalogData; asset: CatalogAsset; slotId: string | null; act: Act };

// Who holds it, and give it to… any look of any character (in its usual slot).
function Holders({ data, asset, slotId, act }: HoldersProps): JSX.Element {
  const holders = holdersOf(data, asset.id);
  const nameOf = (id: string) => data.characters.find((c) => c.id === id)?.name ?? "";
  const items = data.looks.filter((look) => !holders.some((h) => h.look.id === look.id))
    .map((look) => ({ id: look.id, label: `${nameOf(look.character_id)} · ${look.name}` }));
  const give = (lookId: string) => slotId && act(api.catalog.looks.slot({ look_id: lookId, slot_id: slotId, asset_id: asset.id }), t("gave {name}", { name: asset.name }));
  return (
    <Field label={t("who holds it")}>
      <div class="cat-chips">
        {holders.map((h) => <Chip key={h.look.id + h.slot} title={h.slot}>{h.name} · {h.look.name}</Chip>)}
        <MenuButton label={t("give it to…")} items={items} disabled={!slotId || !items.length} onPick={give}
          title={slotId ? (items.length ? "" : t("every look holds it already")) : t("choose the slot it is held in first")} />
      </div>
    </Field>
  );
}
