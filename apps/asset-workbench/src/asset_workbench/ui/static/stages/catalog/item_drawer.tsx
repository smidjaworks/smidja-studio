// The editor for one background or one asset, in the same drawer the matrix cells use. Both have a
// status, a priority, a size, a linked file, tags and notes; an asset may also carry animations,
// which are edited as cells of their own. An item (an asset under Item, or one given a slot) has
// its grip, slot, usual way and layer and who holds it too (item_fields.tsx). Nothing is written
// until save; closed before it, the drawer keeps what was typed and opens on it again.

import type { JSX } from "preact";
import { Switch } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { NumberField, TextField } from "../../ui/fields.js";
import { LAYER_OPTIONS, StatusTag } from "../../shared/catalog_status.js";
import { LinkField } from "./link_field.js";
import { ItemFields, itemDraft } from "./item_fields.js";
import type { ItemDraft } from "./item_fields.js";
import { typesUnder } from "./items_model.js";
import type { FieldLink } from "./link_field.js";
import * as api from "../../lib/api.js";
import { createDrafts, onOwnerGone, useDraft } from "../../lib/unsaved.js";
import { useAction } from "../../ui/action.js";
import { Drawer } from "../../ui/drawer.js";
import { ConfirmButton, Field, NotesField, PriorityField, StatusField, TagsField, Unsaved, counted, usedBy } from "./fields.js";
import { forgetCells } from "./cell_drawer.js";
import { text, wholeField } from "./state.js";
import type { CatalogContext, CatalogData, CatalogDrawer } from "./state.js";
import { indexById } from "../../lib/collections.js";
import { t, tn } from "../../lib/i18n.js";

type Status = Schema<"Status">;
type Priority = Schema<"Priority">;
type Background = Schema<"Background">;
type Asset = Schema<"Asset">;
// What a background and an asset both carry, as their forms hold it.
type Provenance = { source: FieldLink | null; artist: string; license: string; notes: string; tags: string[] };
type BackgroundDraft = Provenance & {
  area_id: string; name: string; type: Background["type"]; depth: string; w: string; h: string; tileable: boolean;
  variant: string; status: string; priority: string;
};
type AssetDraft = Provenance & ItemDraft & { name: string; type_id: string; status: string; priority: string; w: string; h: string };
type DrawerOf<Kind> = Extract<CatalogDrawer, { kind: Kind }>;
type ItemDrawerProps = Pick<CatalogContext, "data" | "act" | "open"> & { drawer: DrawerOf<"background" | "asset">; still?: boolean; onClose: () => void };

// What was typed and not saved: a background's by its area and id, an asset's by id; a new one by
// where it was asked for.
const backgroundDrafts = createDrafts<BackgroundDraft>();
const backgroundKey = (areaId: string, id: string): string => `${areaId}:${id}`;
// An area removed takes its backgrounds with it, and what was typed into them and into a new one for it.
onOwnerGone((owner) => { if (owner.kind === "area") backgroundDrafts.forgetWhere((key) => key.startsWith(backgroundKey(owner.id, ""))); });
const newAssetKey = (typeId: string): string => `new:${typeId}`;
// Asset types removed: no new one is asked for under them any more.
export const forgetNewAssets = (typeIds: ReadonlySet<string | null>): void =>
  typeIds.forEach((id) => { if (id) assetDrafts.forget(newAssetKey(id)); });
const assetDrafts = createDrafts<AssetDraft>();

// "Sprite > Prop > Furniture" for an asset type, from the tree.
export function typePath(types: ReadonlyArray<Schema<"AssetType">>, id: string | null): string {
  const byId = indexById(types);
  const names: string[] = [];
  for (let at = id === null ? undefined : byId.get(id); at; at = at.parent_id === null ? undefined : byId.get(at.parent_id)) names.unshift(at.name);
  return names.join(" › ");
}

function backgroundDraft(data: CatalogData, drawer: DrawerOf<"background">, found: Background | undefined): BackgroundDraft {
  return found ? { ...found, w: text(found.w), h: text(found.h), depth: text(found.depth) }
    : { area_id: drawer.areaId || data.areas[0]?.id || "", name: drawer.name || "", type: "parallax", depth: "0", w: "", h: "", tileable: false,
        variant: "", status: "missing", priority: "must", source: null, artist: "", license: "", notes: "", tags: [] };
}

function BackgroundDrawer({ data, drawer, act, still, onClose }: ItemDrawerProps & { drawer: DrawerOf<"background"> }): JSX.Element {
  const found = data.backgrounds.find((b) => b.id === drawer.id);
  const { draft, set, isUnsaved, forget } = useDraft(backgroundDrafts, backgroundKey(found?.area_id ?? drawer.areaId ?? "", found?.id ?? `new:${drawer.name ?? ""}`), backgroundDraft(data, drawer, found));
  const done = () => { forget(); onClose(); };
  const saving = useAction();
  const save = () => saving.run(() =>
    act(api.catalog.backgrounds.save({
      ...(found ? { id: found.id } : {}), area_id: draft.area_id, name: draft.name, type: draft.type, depth: Number(draft.depth) || 0,
      w: wholeField(draft.w), h: wholeField(draft.h), tileable: draft.tileable, variant: draft.variant,
      status: draft.status as Status, priority: draft.priority as Priority, // the form's choices are the schema's
      source: draft.source, artist: draft.artist, license: draft.license, notes: draft.notes, tags: draft.tags,
    }), t("saved {name}", { name: draft.name })).then((saved) => saved && done()));
  const remove = () => act(api.catalog.backgrounds.remove((found as Background).id), t("removed {name}", { name: (found as Background).name })).then((removed) => removed && done()); // only a saved background offers remove
  const area = data.areas.find((a) => a.id === draft.area_id);
  return (
    <Drawer still={still} title={found ? `${area?.name || "?"} · ${found.name}` : t("new background")} hint={found ? t("background") : t("one layer or scene an area needs")} onClose={onClose}
      actions={isUnsaved && <Unsaved onRevert={forget} />}
      foot={<>{found && <ConfirmButton what={t("this background")} kind={t("background")} onConfirm={remove} used={found.source ? t("its file is linked") : ""} />}
        <button type="button" class="btn filled" disabled={!draft.name.trim() || !draft.area_id || saving.busy} aria-busy={saving.busy} onClick={save}>{found ? t("save") : t("add")}</button></>}>
      <Field label={t("area")}>
        <SelectBox label={t("area")} value={draft.area_id} options={data.areas.map((a) => ({ value: a.id, label: a.name }))} onChange={(e) => set({ area_id: e.currentTarget.value })} /></Field>
      <TextField label={t("name")} value={draft.name} placeholder={t("far hills")} onInput={(e) => set({ name: e.currentTarget.value })} />
      <div class="cat-grid2">
        <Field label={t("type")}>
          <SelectBox label={t("type")} value={draft.type} options={LAYER_OPTIONS} onChange={(e) => set({ type: e.currentTarget.value as Background["type"] })} /></Field>
        <NumberField label={t("layer depth")} title={t("parallax order: lower is further back")} value={draft.depth} min={0} onInput={(e) => set({ depth: e.currentTarget.value })} />
        <NumberField label={t("width")} value={draft.w} min={1} unit="px" stepper={false} onInput={(e) => set({ w: e.currentTarget.value })} />
        <NumberField label={t("height")} value={draft.h} min={1} unit="px" stepper={false} onInput={(e) => set({ h: e.currentTarget.value })} />
        <TextField label={t("variant")} placeholder={t("night, rain")} value={draft.variant} onInput={(e) => set({ variant: e.currentTarget.value })} />
        <Switch label={t("tileable")} checked={draft.tileable} onChange={() => set({ tileable: !draft.tileable })} />
        <StatusField value={draft.status} onChange={(status) => set({ status })} />
        <PriorityField value={draft.priority} onChange={(priority) => set({ priority })} />
      </div>
      <ProvenanceFields draft={draft} set={set} />
    </Drawer>
  );
}

type ProvenanceFieldsProps = { draft: Provenance; set: (change: Partial<Provenance>) => void };

// Where a thing came from and what it is for, the same on a background and an asset: its source
// link, artist and license, its tags and notes.
function ProvenanceFields({ draft, set }: ProvenanceFieldsProps): JSX.Element {
  return (
    <>
      <LinkField label={t("source")} value={draft.source} onChange={(source) => set({ source })} />
      <div class="cat-grid2">
        <TextField label={t("artist")} value={draft.artist} onInput={(e) => set({ artist: e.currentTarget.value })} />
        <TextField label={t("licence")} value={draft.license} onInput={(e) => set({ license: e.currentTarget.value })} />
      </div>
      <TagsField tags={draft.tags} onChange={(tags) => set({ tags })} />
      <NotesField value={draft.notes} onChange={(notes) => set({ notes })} />
    </>
  );
}

function assetDraft(drawer: DrawerOf<"asset">, found: Asset | undefined): AssetDraft {
  return found ? { ...found, ...itemDraft(found), type_id: found.type_id ?? "", w: text(found.w), h: text(found.h) }
    : { name: "", type_id: drawer.typeId || "", status: "", priority: "must", w: "", h: "", source: null, artist: "", license: "", notes: "", tags: [], ...itemDraft(undefined) };
}

// An item: given a slot, or filed under Item (the seeded parent of weapons, accessories and outfits)
// or under the type a slot takes; by id, so a type may be renamed or filed elsewhere.
const isItem = (data: CatalogData, draft: AssetDraft): boolean =>
  !!draft.slot_id || [data.item_type_id, ...data.item_slots.map((slot) => slot.type_id)]
    .some((id) => typesUnder(data.asset_types, id).has(draft.type_id));

function AssetDrawer({ data, drawer, act, open, still, onClose }: ItemDrawerProps & { drawer: DrawerOf<"asset"> }): JSX.Element {
  const found = data.assets.find((a) => a.id === drawer.id);
  const { draft, set, isUnsaved, forget } = useDraft(assetDrafts, drawer.id ?? newAssetKey(drawer.typeId ?? ""), assetDraft(drawer, found));
  const saving = useAction();
  const save = () => saving.run(() =>
    act(api.catalog.assets.save({
      ...(found ? { id: found.id } : {}), name: draft.name, type_id: draft.type_id || null, ...(draft.status ? { status: draft.status as Status } : {}),
      priority: draft.priority as Priority, w: wholeField(draft.w), h: wholeField(draft.h), // the form's choices are the schema's
      source: draft.source, artist: draft.artist, license: draft.license, notes: draft.notes, tags: draft.tags,
      grip: draft.grip, slot_id: draft.slot_id, usually: draft.usually, layer: draft.layer,
    }), t("saved {name}", { name: draft.name })).then((saved) => { if (saved) { forget(); if (found) onClose(); else open({ kind: "asset", id: saved.id }); } }));
  const remove = () => act(api.catalog.assets.remove((found as Asset).id), t("removed {name}", { name: (found as Asset).name })) // only a saved asset offers remove
    .then((removed) => { if (removed) { forget(); forgetCells({ ownerId: (found as Asset).id }); onClose(); } });
  const mine = found ? data.animations.filter((a) => a.asset_id === found.id) : [];
  return (
    <Drawer still={still} title={found ? found.name : t("new asset")} hint={found ? typePath(data.asset_types, found.type_id) || t("asset") : t("a prop, item, pickup, effect or UI element")} onClose={onClose}
      actions={isUnsaved && <Unsaved onRevert={forget} />}
      foot={<>{found && <ConfirmButton what={t("this asset")} kind={t("asset")} onConfirm={remove} used={[found.source && t("its file is linked"),
        usedBy([counted(mine.length, (n) => tn(n, "{n} animation", "{n} animations"))])].filter(Boolean).join("; ")} />}
        <button type="button" class="btn filled" disabled={!draft.name.trim() || saving.busy} aria-busy={saving.busy} onClick={save}>{found ? t("save") : t("add")}</button></>}>
      <TextField label={t("name")} value={draft.name} placeholder={t("Lantern")} onInput={(e) => set({ name: e.currentTarget.value })} />
      <div class="cat-grid2">
        <Field label={t("type")}>
          <SelectBox label={t("asset type")} value={draft.type_id || ""} placeholder={t("no type")}
            options={[{ value: "", label: t("no type") }, ...data.asset_types.map((type) => ({ value: type.id, label: typePath(data.asset_types, type.id) }))]}
            onChange={(e) => set({ type_id: e.currentTarget.value })} /></Field>
        <StatusField none={t("the type's default")} value={draft.status} onChange={(status) => set({ status })} />
        <NumberField label={t("width")} value={draft.w} min={1} unit="px" stepper={false} onInput={(e) => set({ w: e.currentTarget.value })} />
        <NumberField label={t("height")} value={draft.h} min={1} unit="px" stepper={false} onInput={(e) => set({ h: e.currentTarget.value })} />
        <PriorityField value={draft.priority} onChange={(priority) => set({ priority })} />
      </div>
      {isItem(data, draft) && <ItemFields data={data} asset={found} draft={draft} set={set} act={act} />}
      <ProvenanceFields draft={draft} set={set} />
      {found && <AssetAnimations data={data} asset={found} open={open} />}
    </Drawer>
  );
}

type AssetAnimationsProps = { data: CatalogData; asset: Asset; open: (drawer: CatalogDrawer) => void };

// The animations an asset carries, each opening as a cell of its own, and one more to add.
function AssetAnimations({ data, asset, open }: AssetAnimationsProps): JSX.Element {
  const types = data.anim_types;
  const mine = data.animations.filter((a) => a.asset_id === asset.id);
  return (
    <Field label={t("animation")} hint={t("a chest opening, a torch flickering")}>
      <div class="cat-chips row gap-8">
        {mine.map((a) => (
          <button type="button" key={a.id} class="cat-animchip"
            onClick={() => open({ kind: "assetAnim", ownerId: asset.id, typeId: a.anim_type_id })}>
            {types.find((type) => type.id === a.anim_type_id)?.name || "?"} <StatusTag status={a.status} /></button>
        ))}
        <SelectBox label={t("add an animation")} placeholder={t("add an animation…")} value=""
          options={types.filter((type) => !mine.some((a) => a.anim_type_id === type.id)).map((type) => ({ value: type.id, label: type.name }))}
          onChange={(e) => open({ kind: "assetAnim", ownerId: asset.id, typeId: e.currentTarget.value })} />
      </div></Field>
  );
}

export function ItemDrawer(props: ItemDrawerProps): JSX.Element {
  const { drawer } = props;
  return drawer.kind === "background" ? <BackgroundDrawer {...props} drawer={drawer} /> : <AssetDrawer {...props} drawer={drawer} />;
}
