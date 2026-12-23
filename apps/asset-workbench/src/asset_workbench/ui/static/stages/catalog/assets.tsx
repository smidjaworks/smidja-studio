// Everything that is not a character or a background: props, items, pickups, projectiles, UI,
// icons, effects. The types are a tree you edit (Sprite > Prop > Furniture), each with the status
// a new asset of that type starts as; the assets are filed under them.

import type { JSX } from "preact";
import { CatAdd, CatFrame, CatSearch, matches } from "./frame.js";
import { useState } from "../../vendor/hooks.module.js";
import { SelectBox } from "../../ui/select.js";
import { TextField } from "../../ui/fields.js";
import { IconBox, IconMore, IconPencil, IconPlus } from "../../ui/icons.js";
import { MenuButton } from "../../ui/menus.js";
import { DataTable, oneGroup } from "../../ui/data_table.js";
import type { Column } from "../../ui/data_table.js";
import { Avatar, STATUS_OPTIONS, StatusTag } from "../../shared/catalog_status.js";
import { typePath } from "./item_drawer.js";
import * as api from "../../lib/api.js";
import { sizeText } from "../../lib/format.js";
import { ConfirmButton, Field, FormActions, counted, usedBy } from "./fields.js";
import { EmptyState, NoMatch } from "../../ui/empty.js";
import type { Act, CatalogContext, CatalogData, CatalogDrawer } from "./state.js";
import { t, tn, tw } from "../../lib/i18n.js";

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
      <FormActions canSave={!!draft.name.trim()} saveLabel={item.id ? t("save") : t("add")} onSave={save} onCancel={onDone}>
        {item.id && <ConfirmButton what={t("this asset type")} kind={t("asset type")} onConfirm={remove} used={usedBy([
          counted(data.assets.filter((a) => within(data.asset_types, item.id as string).has(a.type_id)).length, (n) => tn(n, "{n} asset", "{n} assets")),
        ])} />}
      </FormActions>
    </div>
  );
}

type TypeListProps = { data: CatalogData; chosen: string; onChoose: (id: string) => void };

// The types in the list (ok-k5): *all assets* first, then each type under its parent, each with how
// many assets are filed under it; the short row height.
function TypeList({ data, chosen, onChoose }: TypeListProps): JSX.Element {
  const childrenOf = (parent: string | null) => data.asset_types.filter((type) => (type.parent_id || null) === parent);
  const count = (id: string) => data.assets.filter((a) => within(data.asset_types, id).has(a.type_id)).length;
  const row = (id: string, name: string, n: number, depth: number) => (
    <button type="button" key={id || "all"} class={"cat-item small" + (chosen === id ? " on" : "")} aria-pressed={chosen === id}
      style={depth ? `padding-left:${14 + depth * 14}px` : undefined} onClick={() => onChoose(id)}>
      <span class="grow"><b>{name}</b></span><span class="hint mono">{n}</span></button>
  );
  const branch = (parent: string | null, depth: number): JSX.Element[] =>
    childrenOf(parent).flatMap((type) => [row(type.id, type.name, count(type.id), depth), ...branch(type.id, depth + 1)]);
  return <div class="panel" role="group" aria-label={t("asset types")}>{row("", t("all assets"), data.assets.length, 0)}{branch(null, 0)}</div>;
}

type AssetsHeadProps = { data: CatalogData; chosen: string; onType: (id: string) => void };

// The detail's one head: the type (or *all assets*), what it holds, and ⋯ (a type added, this one edited).
function AssetsHead({ data, chosen, onType }: AssetsHeadProps): JSX.Element {
  const n = chosen ? data.assets.filter((a) => within(data.asset_types, chosen).has(a.type_id)).length : data.assets.length;
  const items = [{ id: "new", label: t("add a type…"), icon: <IconPlus size="md" /> },
    ...(chosen ? [{ id: chosen, label: t("edit this type…"), icon: <IconPencil size="md" /> }] : [])];
  return (
    <div class="cat-head"><div class="cat-row head">
      <div class="grow"><h2>{chosen ? typePath(data.asset_types, chosen) : t("all assets")}</h2>
        <div class="hint">{chosen ? tn(n, "{n} asset", "{n} assets") : `${t("everything that is not a character or a background")} · ${n}`}</div></div>
      <MenuButton icon={<IconMore size="md" />} label={t("more for the asset types")} title={t("more")} items={items} onPick={onType} />
    </div></div>
  );
}

type AssetsTabProps = Pick<CatalogContext, "data" | "act" | "open">;

export function AssetsTab({ data, act, open }: AssetsTabProps): JSX.Element {
  const [chosen, setChosen] = useState("");
  const [editing, setEditing] = useState<string | null>(null); // a type id, or "new"
  const [query, setQuery] = useState("");
  const scope = chosen ? within(data.asset_types, chosen) : null;
  const shown = data.assets.filter((a) => (!scope || scope.has(a.type_id)) && matches(`${a.name} ${a.tags.join(" ")}`, query));
  const editedType = editing && editing !== "new" ? data.asset_types.find((type) => type.id === editing) : undefined;
  const add = () => open({ kind: "asset", id: null, typeId: chosen });
  return (
    <CatFrame tools={<><CatSearch label={t("find an asset")} value={query} onQuery={setQuery} /><CatAdd noun={t("asset")} onAdd={add} /></>}><div class="cat-split">
      <TypeList data={data} chosen={chosen} onChoose={setChosen} />
      <div class="cat-main cat-detail">
        <AssetsHead data={data} chosen={chosen} onType={setEditing} />
        {editing === "new" && <TypeForm data={data} item={{}} parentId={chosen} act={act} onDone={() => setEditing(null)} />}
        {editedType && <TypeForm key={editing} data={data} item={editedType} act={act} onDone={() => setEditing(null)} />}
        <AssetList data={data} shown={shown} query={query} open={open} onAdd={add} onClear={() => { setQuery(""); setChosen(""); }} />
      </div>
    </div></CatFrame>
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

// The assets filed under the type picked that the search finds, in the one table; or the one empty
// state, centred in the detail, or why the search left none.
function AssetList({ data, shown, query, open, onAdd, onClear }: AssetListProps): JSX.Element {
  if (data.assets.length === 0) {
    return (
      <EmptyState className="cat-empty" icon={IconBox} title={t("no assets yet")}
        action={<button type="button" class="btn tonal" onClick={onAdd}><IconPlus size="sm" /> {t("asset")}</button>}>{t("props, items, pickups, projectiles, UI, icons and effects the game needs")}</EmptyState>
    );
  }
  return <DataTable label={t("assets")} columns={assetColumns(data)} groups={oneGroup(shown)} keyOf={(a) => a.id} atOf={(a) => shown.indexOf(a)}
    onRowClick={(_event, asset) => open({ kind: "asset", id: asset.id })}
    empty={<NoMatch inline title={query.trim() ? t("no asset matches “{query}”", { query: query.trim() }) : t("no asset of this type")}
      clear={t("clear filters, show all {n}", { n: data.assets.length })} onClear={onClear}>{query.trim()
        ? t("The search hides every asset.") : t("Pick another type, or add one of this type.")}</NoMatch>} />;
}

// The table's columns: the asset, its type, size, its animations approved, status and priority.
function assetColumns(data: CatalogData): Column<Asset>[] {
  const moving = (asset: Asset) => data.animations.filter((n) => n.asset_id === asset.id);
  return [
    { id: "name", label: t("asset"), cell: (a) => <span class="who"><Avatar name={a.name} size="s" /><b>{a.name}</b>{a.tags.length > 0 && <span class="hint"> {a.tags.join(", ")}</span>}</span> },
    { id: "type", label: t("type"), width: "160px", cell: (a) => <span class="hint">{typePath(data.asset_types, a.type_id) || "–"}</span> },
    { id: "size", label: t("size"), width: "90px", cell: (a) => <span class="mono hint">{sizeText(a.w, a.h) || "–"}</span> },
    { id: "animation", label: t("animation"), width: "130px", cell: (a) => {
      const all = moving(a);
      return <span class="hint">{all.length ? t("{n} of {count} approved", { n: all.filter((n) => n.status === "approved").length, count: all.length }) : "–"}</span>;
    } },
    { id: "status", label: t("status"), width: "130px", cell: (a) => <StatusTag status={a.status} /> },
    { id: "priority", label: t("priority"), width: "90px", cell: (a) => <span class={"pri " + a.priority}>{tw(a.priority)}</span> },
  ];
}
