"use strict";

// The editor for one background or one asset, in the same drawer the matrix cells use. Both have a
// status, a priority, a size, a linked file, tags and notes; an asset may also carry animations,
// which are edited as cells of their own. Nothing is written until save.

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { Switch } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { NumberField, TextField } from "../../ui/fields.js";
import { LAYER_TYPES, StatusTag } from "../../shared/catalog_status.js";
import { LinkField } from "./link_field.js";
import * as api from "../../lib/api.js";
import { Drawer } from "../../ui/drawer.js";
import { ConfirmButton, Field, NotesField, PriorityField, StatusField, TagsField, usedBy } from "./fields.js";
import { text, whole } from "./state.js";
import { indexById } from "../../lib/collections.js";


// "Sprite > Prop > Furniture" for an asset type, from the tree.
export function typePath(types, id) {
  const byId = indexById(types);
  const names = [];
  for (let at = byId.get(id); at; at = byId.get(at.parent_id)) names.unshift(at.name);
  return names.join(" › ");
}

function BackgroundDrawer({ data, drawer, act, onClose }) {
  const found = data.backgrounds.find((b) => b.id === drawer.id);
  const [d, setD] = useState(() => found ? { ...found, w: text(found.w), h: text(found.h), depth: text(found.depth) }
    : { area_id: drawer.areaId || data.areas[0]?.id || "", name: drawer.name || "", type: "parallax", depth: "0", w: "", h: "", tileable: false,
        variant: "", status: "missing", priority: "must", source: null, artist: "", license: "", notes: "", tags: [] });
  const set = (change) => setD((now) => ({ ...now, ...change }));
  const save = () =>
    act(api.catalog.backgrounds.save({
      ...(found ? { id: found.id } : {}), area_id: d.area_id, name: d.name, type: d.type, depth: Number(d.depth) || 0, w: whole(d.w), h: whole(d.h),
      tileable: d.tileable, variant: d.variant, status: d.status, priority: d.priority, source: d.source, artist: d.artist,
      license: d.license, notes: d.notes, tags: d.tags,
    }), `saved ${d.name}`).then((ok) => ok && onClose());
  const remove = () => act(api.catalog.backgrounds.remove(found.id), `removed ${found.name}`).then((ok) => ok && onClose());
  const area = data.areas.find((a) => a.id === d.area_id);
  return html`<${Drawer} title=${found ? `${area?.name || "?"} · ${found.name}` : "new background"} hint=${found ? "background" : "one layer or scene an area needs"} onClose=${onClose}
    foot=${html`${found && html`<${ConfirmButton} what="this background" onConfirm=${remove} used=${found.source ? "its file is linked" : ""} />`}
      <button type="button" class="btn filled" disabled=${!d.name.trim() || !d.area_id} onClick=${save}>save</button>`}>
    <${Field} label="area">
      <${SelectBox} label="area" value=${d.area_id} options=${data.areas.map((a) => ({ value: a.id, label: a.name }))} onChange=${(e) => set({ area_id: e.currentTarget.value })} /><//>
    <${TextField} label="name" value=${d.name} placeholder="far hills" onInput=${(e) => set({ name: e.currentTarget.value })} />
    <div class="cat-grid2">
      <${Field} label="type">
        <${SelectBox} label="type" value=${d.type} options=${LAYER_TYPES} onChange=${(e) => set({ type: e.currentTarget.value })} /><//>
      <${NumberField} label="layer depth" title="parallax order: lower is further back" value=${d.depth} min=${0} onInput=${(e) => set({ depth: e.currentTarget.value })} />
      <${NumberField} label="width" value=${d.w} min=${1} unit="px" stepper=${false} onInput=${(e) => set({ w: e.currentTarget.value })} />
      <${NumberField} label="height" value=${d.h} min=${1} unit="px" stepper=${false} onInput=${(e) => set({ h: e.currentTarget.value })} />
      <${TextField} label="variant" placeholder="night, rain" value=${d.variant} onInput=${(e) => set({ variant: e.currentTarget.value })} />
      <${Switch} label="tileable" checked=${d.tileable} onChange=${() => set({ tileable: !d.tileable })} />
      <${StatusField} value=${d.status} onChange=${(status) => set({ status })} />
      <${PriorityField} value=${d.priority} onChange=${(priority) => set({ priority })} />
    </div>
    <${LinkField} label="source" value=${d.source} onChange=${(source) => set({ source })} />
    <div class="cat-grid2">
      <${TextField} label="artist" value=${d.artist} onInput=${(e) => set({ artist: e.currentTarget.value })} />
      <${TextField} label="license" value=${d.license} onInput=${(e) => set({ license: e.currentTarget.value })} />
    </div>
    <${TagsField} tags=${d.tags} onChange=${(tags) => set({ tags })} />
    <${NotesField} value=${d.notes} onChange=${(notes) => set({ notes })} />
  <//>`;
}

function AssetDrawer({ data, drawer, act, open, onClose }) {
  const found = data.assets.find((a) => a.id === drawer.id);
  const [d, setD] = useState(() => found ? { ...found, w: text(found.w), h: text(found.h) }
    : { name: "", type_id: drawer.typeId || "", status: "", priority: "must", w: "", h: "", source: null, artist: "", license: "", notes: "", tags: [] });
  const set = (change) => setD((now) => ({ ...now, ...change }));
  const types = data.anim_types;
  const mine = found ? data.animations.filter((a) => a.asset_id === found.id) : [];
  const save = () =>
    act(api.catalog.assets.save({
      ...(found ? { id: found.id } : {}), name: d.name, type_id: d.type_id || null, ...(d.status ? { status: d.status } : {}),
      priority: d.priority, w: whole(d.w), h: whole(d.h), source: d.source, artist: d.artist, license: d.license, notes: d.notes, tags: d.tags,
    }), `saved ${d.name}`).then((saved) => { if (saved) { if (found) onClose(); else open({ kind: "asset", id: saved.id }); } });
  const remove = () => act(api.catalog.assets.remove(found.id), `removed ${found.name}`).then((ok) => ok && onClose());
  return html`<${Drawer} title=${found ? found.name : "new asset"} hint=${found ? typePath(data.asset_types, found.type_id) || "asset" : "a prop, item, pickup, effect or UI element"} onClose=${onClose}
    foot=${html`${found && html`<${ConfirmButton} what="this asset" onConfirm=${remove} used=${[found.source && "its file is linked",
      usedBy([[mine.length, "animation"]])].filter(Boolean).join("; ")} />`}
      <button type="button" class="btn filled" disabled=${!d.name.trim()} onClick=${save}>${found ? "save" : "add"}</button>`}>
    <${TextField} label="name" value=${d.name} placeholder="Lantern" onInput=${(e) => set({ name: e.currentTarget.value })} />
    <div class="cat-grid2">
      <${Field} label="type">
        <${SelectBox} label="asset type" value=${d.type_id || ""} placeholder="no type"
          options=${[{ value: "", label: "no type" }, ...data.asset_types.map((t) => ({ value: t.id, label: typePath(data.asset_types, t.id) }))]}
          onChange=${(e) => set({ type_id: e.currentTarget.value })} /><//>
      <${StatusField} none="the type's default" value=${d.status} onChange=${(status) => set({ status })} />
      <${NumberField} label="width" value=${d.w} min=${1} unit="px" stepper=${false} onInput=${(e) => set({ w: e.currentTarget.value })} />
      <${NumberField} label="height" value=${d.h} min=${1} unit="px" stepper=${false} onInput=${(e) => set({ h: e.currentTarget.value })} />
      <${PriorityField} value=${d.priority} onChange=${(priority) => set({ priority })} />
    </div>
    <${LinkField} label="source" value=${d.source} onChange=${(source) => set({ source })} />
    <div class="cat-grid2">
      <${TextField} label="artist" value=${d.artist} onInput=${(e) => set({ artist: e.currentTarget.value })} />
      <${TextField} label="license" value=${d.license} onInput=${(e) => set({ license: e.currentTarget.value })} />
    </div>
    <${TagsField} tags=${d.tags} onChange=${(tags) => set({ tags })} />
    <${NotesField} value=${d.notes} onChange=${(notes) => set({ notes })} />
    ${found && html`<${Field} label="animation" hint="a chest opening, a torch flickering">
      <div class="cat-chips">
        ${mine.map((a) => html`<button type="button" key=${a.id} class="cat-animchip"
          onClick=${() => open({ kind: "assetAnim", ownerId: found.id, typeId: a.anim_type_id })}>
          ${types.find((t) => t.id === a.anim_type_id)?.name || "?"} <${StatusTag} status=${a.status} /></button>`)}
        <${SelectBox} label="add an animation" placeholder="add an animation…" value=""
          options=${types.filter((t) => !mine.some((a) => a.anim_type_id === t.id)).map((t) => ({ value: t.id, label: t.name }))}
          onChange=${(e) => open({ kind: "assetAnim", ownerId: found.id, typeId: e.currentTarget.value })} />
      </div><//>`}
  <//>`;
}

export function ItemDrawer(props) {
  return props.drawer.kind === "background" ? html`<${BackgroundDrawer} ...${props} />` : html`<${AssetDrawer} ...${props} />`;
}
