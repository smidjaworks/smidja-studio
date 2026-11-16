// Everything that is not a character or a background: props, items, pickups, projectiles, UI,
// icons, effects. The types are a tree you edit (Sprite > Prop > Furniture), each with the status
// a new asset of that type starts as; the assets are filed under them.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { SelectBox } from "../../ui/select.js";
import { TextField } from "../../ui/fields.js";
import { IconPlus } from "../../ui/icons.js";
import { Avatar, STATUS_OPTIONS, StatusTag } from "../../shared/catalog_status.js";
import { typePath } from "./item_drawer.js";
import * as api from "../../lib/api.js";
import { sizeText } from "../../lib/format.js";
import { ConfirmButton, Field, FormActions, counted, usedBy } from "./fields.js";
import { EmptyState, NoMatch } from "../../ui/empty.js";
import { PageHead } from "../../ui/page_head.js";
import type { Act, CatalogContext, CatalogData, CatalogDrawer } from "./state.js";
import { t, tn } from "../../lib/i18n.js";

type AssetType = Schema<"AssetType">;
type Asset = Schema<"Asset">;
type TypeDraft = { name: string; default_status: string; parent_id: string };

// The ids of a type and everything under it.
function within(types: ReadonlyArray<AssetType>, id: string): Set<string | null> {
  const found = new Set<string | null>([id]);
  for (let isGrowing = true; isGrowing;) {
    isGrowing = false;
    for (const type of types) {
      if (type.parent_id && found.has(type.parent_id) && !found.has(type.id)) { found.add(type.id); isGrowing = true; }
    }
  }
  return found;
}

type TypeFormProps = { data: CatalogData; item: Partial<AssetType>; parentId?: string; act: Act; onDone: () => void };

function TypeForm({ data, item, parentId, act, onDone }: TypeFormProps): JSX.Element {
  const [draft, setDraft] = useState<TypeDraft>({ name: item.name || "", default_status: item.default_status || "missing", parent_id: item.id ? item.parent_id || "" : parentId || "" });
  const blocked = item.id ? within(data.asset_types, item.id) : new Set<string | null>();
  const save = () =>
    act(api.catalog.assetTypes.save({ ...(item.id ? { id: item.id } : {}), name: draft.name, default_status: draft.default_status as AssetType["default_status"], parent_id: draft.parent_id || null }), // the status picked is one of STATUS_OPTIONS
      t("saved {name}", { name: draft.name })).then((saved) => saved && onDone());
  const remove = () =>
    act(api.catalog.assetTypes.remove(item.id as string), t("removed {name} and the types under it; its assets keep their place without a type", { name: item.name })).then((removed) => removed && onDone()); // only a saved type offers remove
  return (
    <div class="cat-inline panel">
      <TextField label={t("type")} value={draft.name} placeholder={t("Lanterns")} onInput={(e) => setDraft({ ...draft, name: e.currentTarget.value })} />
      <Field label={t("sits under")}>
        <SelectBox label={t("sits under")} value={draft.parent_id} placeholder={t("top level")}
          options={[{ value: "", label: t("top level") }, ...data.asset_types.filter((type) => !blocked.has(type.id)).map((type) => ({ value: type.id, label: typePath(data.asset_types, type.id) }))]}
          onChange={(e) => setDraft({ ...draft, parent_id: e.currentTarget.value })} /></Field>
      <Field label={t("a new asset starts as")}>
        <SelectBox label={t("default status")} value={draft.default_status} options={STATUS_OPTIONS} onChange={(e) => setDraft({ ...draft, default_status: e.currentTarget.value })} /></Field>
      <FormActions canSave={!!draft.name.trim()} saveLabel={item.id ? t("save") : t("add type")} onSave={save} onCancel={onDone}>
        {item.id && <ConfirmButton what={t("this asset type")} kind={t("asset type")} onConfirm={remove} used={usedBy([
          counted(data.assets.filter((a) => within(data.asset_types, item.id as string).has(a.type_id)).length, (n) => tn(n, "{n} asset", "{n} assets")),
        ])} />}
      </FormActions>
    </div>
  );
}

type TypeTreeProps = { data: CatalogData; chosen: string; onChoose: (id: string) => void; onEdit: (id: string) => void };

function TypeTree({ data, chosen, onChoose, onEdit }: TypeTreeProps): JSX.Element {
  const childrenOf = (parent: string | null) => data.asset_types.filter((type) => (type.parent_id || null) === parent);
  const count = (id: string) => data.assets.filter((a) => within(data.asset_types, id).has(a.type_id)).length;
  const branch = (parent: string | null, depth: number): JSX.Element[] => childrenOf(parent).map((type) => (
    <div key={type.id}>
      <div class={"cat-node" + (chosen === type.id ? " on" : "")} style={`padding-left:${8 + depth * 14}px`}>
        <button type="button" class="cat-nodebtn" aria-pressed={chosen === type.id} onClick={() => onChoose(chosen === type.id ? "" : type.id)}>
          <span>{type.name}</span><span class="n mono">{count(type.id)}</span></button>
        <button type="button" class="btn text small" aria-label={t("edit {name}", { name: type.name })} onClick={() => onEdit(type.id)}>{t("edit")}</button>
      </div>
      {branch(type.id, depth + 1)}
    </div>
  ));
  return <div class="panel cat-tree" role="tree" aria-label={t("asset types")}>{branch(null, 0)}</div>;
}

type AssetsTabProps = Pick<CatalogContext, "data" | "act" | "open">;

export function AssetsTab({ data, act, open }: AssetsTabProps): JSX.Element {
  const [chosen, setChosen] = useState("");
  const [editing, setEditing] = useState<string | null>(null); // a type id, or "new"
  const [query, setQuery] = useState("");
  const scope = chosen ? within(data.asset_types, chosen) : null;
  const needle = query.trim().toLowerCase();
  const shown = data.assets.filter((a) => (!scope || scope.has(a.type_id))
    && (!needle || `${a.name} ${a.tags.join(" ")}`.toLowerCase().includes(needle)));
  const editedType = editing && editing !== "new" ? data.asset_types.find((type) => type.id === editing) : undefined;
  return (
    <div class="cat-page cat-split">
      <div class="cat-list">
        <div class="cat-row"><h2>{t("types")}</h2><span class="grow"></span>
          <button type="button" class="btn tonal" onClick={() => setEditing("new")}><IconPlus size="md" /> {t("type")}</button></div>
        {editing === "new" && <TypeForm data={data} item={{}} parentId={chosen} act={act} onDone={() => setEditing(null)} />}
        {editing && editing !== "new" && <TypeForm key={editing} data={data} item={editedType as AssetType} act={act} onDone={() => setEditing(null)} />}
        <TypeTree data={data} chosen={chosen} onChoose={setChosen} onEdit={setEditing} />
        <p class="hint">{t("Pick a type to list only what is filed under it. New assets start with their type's status.")}</p>
      </div>
      <div class="cat-main">
        <PageHead title={t("assets")} hint={chosen ? typePath(data.asset_types, chosen) : t("everything that is not a character or a background")}>
          <TextField bare type="search" className="plib-search" label={t("search assets")} placeholder={t("search")} value={query} onInput={(e) => setQuery(e.currentTarget.value)} />
          <span class="grow"></span>
          <button type="button" class="btn filled" onClick={() => open({ kind: "asset", id: null, typeId: chosen })}><IconPlus size="md" /> {t("asset")}</button></PageHead>
        <AssetList data={data} shown={shown} query={query} open={open} onAdd={() => open({ kind: "asset", id: null, typeId: chosen })}
          onClear={() => { setQuery(""); setChosen(""); }} />
      </div>
    </div>
  );
}

type AssetListProps = {
  data: CatalogData;
  shown: Asset[];
  query: string;
  open: (drawer: CatalogDrawer) => void;
  onAdd: () => void;
  onClear: () => void;
};

// The assets filed under the type picked that the search finds, or why there are none.
function AssetList({ data, shown, query, open, onAdd, onClear }: AssetListProps): JSX.Element {
  if (data.assets.length === 0) {
    return (
      <EmptyState icon={IconPlus} title={t("no assets yet")}
        action={<button type="button" class="btn filled" onClick={onAdd}>{t("add an asset")}</button>}>{t("Props, items, pickups, projectiles, UI, icons and effects the game needs. Add the first one.")}</EmptyState>
    );
  }
  if (shown.length === 0) {
    return (
      <NoMatch inline title={query.trim() ? t("no asset matches “{query}”", { query: query.trim() }) : t("no asset of this type")}
        clear={t("clear filters, show all {n}", { n: data.assets.length })} onClear={onClear}>{query.trim()
          ? t("The search hides every asset.") : t("Pick another type, or add one of this type.")}</NoMatch>
    );
  }
  return (
    <div class="cat-list-box">
      <div class="cat-at head"><span>{t("asset")}</span><span>{t("type")}</span><span>{t("size")}</span><span>{t("animation")}</span><span>{t("status")}</span><span>{t("priority")}</span></div>
      {shown.map((asset) => <AssetLine key={asset.id} data={data} asset={asset} onOpen={() => open({ kind: "asset", id: asset.id })} />)}
    </div>
  );
}

type AssetLineProps = { data: CatalogData; asset: Asset; onOpen: () => void };

function AssetLine({ data, asset, onOpen }: AssetLineProps): JSX.Element {
  const moving = data.animations.filter((n) => n.asset_id === asset.id);
  return (
    <button type="button" class="cat-at" onClick={onOpen}>
      <span class="who"><Avatar name={asset.name} size="s" /><span><b>{asset.name}</b>{asset.tags.length > 0 && <> <span class="hint">{asset.tags.join(", ")}</span></>}</span></span>
      <span class="hint">{typePath(data.asset_types, asset.type_id) || "-"}</span>
      <span class="mono hint">{sizeText(asset.w, asset.h) || "-"}</span>
      <span class="hint">{moving.length ? `${moving.filter((n) => n.status === "approved").length} / ${moving.length} approved` : "-"}</span>
      <StatusTag status={asset.status} /><span><span class={"pri " + asset.priority}>{asset.priority}</span></span>
    </button>
  );
}
