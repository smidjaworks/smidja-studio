// Setup's item slots (looks canvas 2026-11-17): the game's list of where a look's items go (main
// hand, off hand, head, shoulders, back, waist, outfit, and any the game adds), each with the point
// of the animations it rides, the layer an item in it is drawn on, the asset type its items are
// usually filed under, and whether what goes in it is always drawn in (an outfit).

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { Segmented, Switch } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { TextField } from "../../ui/fields.js";
import * as api from "../../lib/api.js";
import type { Column } from "../../ui/data_table.js";
import { Field, counted, usedBy } from "./fields.js";
import { EditFoot, EditRow, SetupTable } from "./setup_table.js";
import type { RowFormProps, SetupRemoval } from "./setup_table.js";
import { LAYER_CHOICES } from "./items_model.js";
import { typePath } from "./item_drawer.js";
import type { Act, CatalogData, ItemSlot } from "./state.js";
import { t, tn } from "../../lib/i18n.js";

type Lists = { data: CatalogData; act: Act };
type SlotDraft = { name: string; point: string; layer: ItemSlot["layer"]; drawn_only: boolean; type_id: string };

function SlotForm({ data, item, span, act, onDone }: RowFormProps<ItemSlot, Lists>): JSX.Element {
  const [draft, setDraft] = useState<SlotDraft>({ name: item.name || "", point: item.point || "", layer: item.layer || "front",
    drawn_only: item.drawn_only ?? false, type_id: item.type_id || "" });
  const set = (change: Partial<SlotDraft>) => setDraft((now) => ({ ...now, ...change }));
  const save = () => act(api.catalog.itemSlots.save({ ...(item.id ? { id: item.id } : {}), name: draft.name, point: draft.point || null,
    layer: draft.layer, drawn_only: draft.drawn_only, type_id: draft.type_id || null }), t("saved {name}", { name: draft.name })).then((saved) => saved && onDone());
  const types = [{ value: "", label: t("any type") }, ...data.asset_types.map((type) => ({ value: type.id, label: typePath(data.asset_types, type.id) }))];
  return (
    <>
      <EditRow span={span}>
      <TextField label={t("name")} value={draft.name} placeholder={t("tail")} onInput={(e) => set({ name: e.currentTarget.value })} />
      <TextField label={t("point")} title={t("the point of her animations an attached item rides, as edit's anchors name it")} value={draft.point}
        placeholder={t("hand")} onInput={(e) => set({ point: e.currentTarget.value })} />
      <Field label={t("layer")}><Segmented label={t("layer")} value={draft.layer} options={LAYER_CHOICES}
        onChange={(layer: ItemSlot["layer"]) => set({ layer })} /></Field>
      <Field label={t("items of")}><SelectBox label={t("items of")} value={draft.type_id} options={types} onChange={(e) => set({ type_id: e.currentTarget.value })} /></Field>
      <Switch label={t("always drawn in")} checked={draft.drawn_only} onChange={() => set({ drawn_only: !draft.drawn_only })} />
      </EditRow>
      <EditFoot span={span} isNew={!item.id} canSave={!!draft.name.trim()} onSave={save} onCancel={onDone} />
    </>
  );
}

const SLOT_COLUMNS: Column<ItemSlot>[] = [
  { id: "name", label: t("name"), width: "180px", cell: (slot) => <b>{slot.name}</b> },
  { id: "point", label: t("point"), width: "140px", cell: (slot) => <span class="hint">{slot.point || "–"}</span> },
  { id: "layer", label: t("layer"), cell: (slot) => <span class="hint">{slot.drawn_only ? t("always drawn in") : slot.layer === "behind" ? t("behind her") : t("in front")}</span> },
];

export function ItemSlots({ data, act }: Lists): JSX.Element {
  const removal = (slot: ItemSlot): SetupRemoval => ({ what: t("this slot"), kind: t("slot"),
    used: usedBy([counted(data.characters.filter((c) => c.items.some((held) => held.slot_id === slot.id)).length,
      (n) => tn(n, "{n} look holds something in it", "{n} looks hold something in it"))]),
    onConfirm: () => act(api.catalog.itemSlots.remove(slot.id), t("removed {name}", { name: slot.name })) });
  return (
    <SetupTable title={t("item slots")} hint={t("where a look's items go: held, worn, or drawn in")} add={t("slot")} none={t("no slots yet")}
      items={data.item_slots} columns={SLOT_COLUMNS} Form={SlotForm} formProps={{ data, act }} removal={removal} />
  );
}
