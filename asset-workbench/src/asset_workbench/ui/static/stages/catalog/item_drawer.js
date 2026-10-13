"use strict";

// The editor for one background or one asset, in the same drawer the matrix cells use. Both have a
// status, a priority, a size, a linked file, tags and notes; an asset may also carry animations,
// which are edited as cells of their own. Nothing is written until save.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { NumberField, SelectBox, Switch, TextField } from "../../ui/components.js";
import { IconX } from "../../ui/icons.js";
import { TagEditor } from "../../shared/marks.js";
import { PRIORITIES, STATUS_OPTIONS, StatusTag } from "../../shared/catalog_status.js";
import { LinkField } from "./link_field.js";
import * as api from "../../lib/api.js";

const BACKGROUND_TYPES = ["parallax", "scene", "tileset", "skybox", "overlay"];
const text = (value) => (value == null ? "" : String(value));
const whole = (value) => (String(value).trim() === "" ? null : Number(value));

// "Sprite > Prop > Furniture" for an asset type, from the tree.
export function typePath(types, id) {
  const byId = new Map(types.map((t) => [t.id, t]));
  const names = [];
  for (let at = byId.get(id); at; at = byId.get(at.parent_id)) names.unshift(at.name);
  return names.join(" › ");
}

function Priority({ value, onChange }) {
  return html`<div class="knob cat-field"><span class="knob-label">priority</span>
    <div class="fseg" role="group" aria-label="priority">
      ${PRIORITIES.map((p) => html`<button type="button" key=${p.id} class=${value === p.id ? "on" : ""}
        aria-pressed=${value === p.id} onClick=${() => onChange(p.id)}>${p.label}</button>`)}
    </div></div>`;
}

function Shell({ title, hint, onClose, children, foot }) {
  useEffect(() => {
    const onKey = (event) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return html`<aside class="cat-drawer" role="dialog" aria-label=${title}>
    <div class="cat-drawer-head"><div><h2>${title}</h2><div class="hint">${hint}</div></div>
      <button type="button" class="icon-btn" title="close" aria-label="close" onClick=${onClose}><${IconX} size=${15} /></button></div>
    <div class="cat-drawer-body">${children}</div>
    <div class="cat-drawer-foot">${foot}</div>
  </aside>`;
}

function Notes({ value, onChange }) {
  return html`<label class="knob cat-field"><span class="knob-label">notes</span>
    <textarea class="cat-notes" rows="3" aria-label="notes" value=${value} onInput=${(e) => onChange(e.currentTarget.value)}></textarea></label>`;
}

function Tags({ tags, onChange }) {
  const box = useRef(null);
  return html`<div class="knob cat-field">
    <${TagEditor} tags=${tags} suggestions=${[]} inputRef=${box}
      onAdd=${(tag) => onChange([...new Set([...tags, tag])])} onRemove=${(tag) => onChange(tags.filter((t) => t !== tag))} /></div>`;
}

function BackgroundDrawer({ data, drawer, act, onClose }) {
  const found = data.backgrounds.find((b) => b.id === drawer.id);
  const [d, setD] = useState(() => found ? { ...found, w: text(found.w), h: text(found.h), depth: text(found.depth) }
    : { area_id: drawer.areaId || data.areas[0]?.id || "", name: drawer.name || "", type: "parallax", depth: "0", w: "", h: "", tileable: false,
        variant: "", status: "missing", priority: "must", source: null, artist: "", license: "", notes: "", tags: [] });
  const [confirming, setConfirming] = useState(false);
  const set = (change) => setD((now) => ({ ...now, ...change }));
  const save = () =>
    act(api.catalog.backgrounds.save({
      ...(found ? { id: found.id } : {}), area_id: d.area_id, name: d.name, type: d.type, depth: Number(d.depth) || 0, w: whole(d.w), h: whole(d.h),
      tileable: d.tileable, variant: d.variant, status: d.status, priority: d.priority, source: d.source, artist: d.artist,
      license: d.license, notes: d.notes, tags: d.tags,
    }), `saved ${d.name}`).then((ok) => ok && onClose());
  const remove = () => act(api.catalog.backgrounds.remove(found.id), `removed ${found.name}`).then((ok) => ok && onClose());
  const area = data.areas.find((a) => a.id === d.area_id);
  return html`<${Shell} title=${found ? `${area?.name || "?"} · ${found.name}` : "New background"} hint=${found ? "background" : "one layer or scene an area needs"} onClose=${onClose}
    foot=${html`${found && (confirming
        ? html`<button type="button" class="btn filled danger" onClick=${remove}>delete it</button><button type="button" class="btn text" onClick=${() => setConfirming(false)}>keep</button>`
        : html`<button type="button" class="btn tonal" onClick=${() => setConfirming(true)}>delete</button>`)}
      <button type="button" class="btn filled" disabled=${!d.name.trim() || !d.area_id} onClick=${save}>save</button>`}>
    <div class="knob cat-field"><span class="knob-label">area</span>
      <${SelectBox} label="area" value=${d.area_id} options=${data.areas.map((a) => ({ value: a.id, label: a.name }))} onChange=${(e) => set({ area_id: e.currentTarget.value })} /></div>
    <${TextField} label="name" value=${d.name} placeholder="far hills" onInput=${(e) => set({ name: e.currentTarget.value })} />
    <div class="cat-grid2">
      <div class="knob cat-field"><span class="knob-label">type</span>
        <${SelectBox} label="type" value=${d.type} options=${BACKGROUND_TYPES} onChange=${(e) => set({ type: e.currentTarget.value })} /></div>
      <${NumberField} label="layer depth" title="parallax order: lower is further back" value=${d.depth} min=${0} onInput=${(e) => set({ depth: e.currentTarget.value })} />
      <${NumberField} label="width" value=${d.w} min=${1} unit="px" stepper=${false} onInput=${(e) => set({ w: e.currentTarget.value })} />
      <${NumberField} label="height" value=${d.h} min=${1} unit="px" stepper=${false} onInput=${(e) => set({ h: e.currentTarget.value })} />
      <${TextField} label="variant" placeholder="night, rain" value=${d.variant} onInput=${(e) => set({ variant: e.currentTarget.value })} />
      <${Switch} label="tileable" checked=${d.tileable} onChange=${() => set({ tileable: !d.tileable })} />
      <div class="knob cat-field"><span class="knob-label">status</span>
        <${SelectBox} label="status" value=${d.status} options=${STATUS_OPTIONS} onChange=${(e) => set({ status: e.currentTarget.value })} /></div>
      <${Priority} value=${d.priority} onChange=${(priority) => set({ priority })} />
    </div>
    <${LinkField} label="source" value=${d.source} onChange=${(source) => set({ source })} />
    <div class="cat-grid2">
      <${TextField} label="artist" value=${d.artist} onInput=${(e) => set({ artist: e.currentTarget.value })} />
      <${TextField} label="license" value=${d.license} onInput=${(e) => set({ license: e.currentTarget.value })} />
    </div>
    <${Tags} tags=${d.tags} onChange=${(tags) => set({ tags })} />
    <${Notes} value=${d.notes} onChange=${(notes) => set({ notes })} />
  <//>`;
}

function AssetDrawer({ data, drawer, act, open, onClose }) {
  const found = data.assets.find((a) => a.id === drawer.id);
  const [d, setD] = useState(() => found ? { ...found, w: text(found.w), h: text(found.h) }
    : { name: "", type_id: drawer.typeId || "", status: "", priority: "must", w: "", h: "", source: null, artist: "", license: "", notes: "", tags: [] });
  const [confirming, setConfirming] = useState(false);
  const set = (change) => setD((now) => ({ ...now, ...change }));
  const types = data.anim_types;
  const mine = found ? data.animations.filter((a) => a.asset_id === found.id) : [];
  const save = () =>
    act(api.catalog.assets.save({
      ...(found ? { id: found.id } : {}), name: d.name, type_id: d.type_id || null, ...(d.status ? { status: d.status } : {}),
      priority: d.priority, w: whole(d.w), h: whole(d.h), source: d.source, artist: d.artist, license: d.license, notes: d.notes, tags: d.tags,
    }), `saved ${d.name}`).then((saved) => { if (saved) { if (found) onClose(); else open({ kind: "asset", id: saved.id }); } });
  const remove = () => act(api.catalog.assets.remove(found.id), `removed ${found.name}`).then((ok) => ok && onClose());
  return html`<${Shell} title=${found ? found.name : "New asset"} hint=${found ? typePath(data.asset_types, found.type_id) || "asset" : "a prop, item, pickup, effect or UI element"} onClose=${onClose}
    foot=${html`${found && (confirming
        ? html`<button type="button" class="btn filled danger" onClick=${remove}>delete it</button><button type="button" class="btn text" onClick=${() => setConfirming(false)}>keep</button>`
        : html`<button type="button" class="btn tonal" onClick=${() => setConfirming(true)}>delete</button>`)}
      <button type="button" class="btn filled" disabled=${!d.name.trim()} onClick=${save}>${found ? "save" : "add"}</button>`}>
    <${TextField} label="name" value=${d.name} placeholder="Wooden chest" onInput=${(e) => set({ name: e.currentTarget.value })} />
    <div class="cat-grid2">
      <div class="knob cat-field"><span class="knob-label">type</span>
        <${SelectBox} label="asset type" value=${d.type_id || ""} placeholder="no type"
          options=${[{ value: "", label: "no type" }, ...data.asset_types.map((t) => ({ value: t.id, label: typePath(data.asset_types, t.id) }))]}
          onChange=${(e) => set({ type_id: e.currentTarget.value })} /></div>
      <div class="knob cat-field"><span class="knob-label">status</span>
        <${SelectBox} label="status" value=${d.status} placeholder="the type's default" options=${[{ value: "", label: "the type's default" }, ...STATUS_OPTIONS]}
          onChange=${(e) => set({ status: e.currentTarget.value })} /></div>
      <${NumberField} label="width" value=${d.w} min=${1} unit="px" stepper=${false} onInput=${(e) => set({ w: e.currentTarget.value })} />
      <${NumberField} label="height" value=${d.h} min=${1} unit="px" stepper=${false} onInput=${(e) => set({ h: e.currentTarget.value })} />
      <${Priority} value=${d.priority} onChange=${(priority) => set({ priority })} />
    </div>
    <${LinkField} label="source" value=${d.source} onChange=${(source) => set({ source })} />
    <div class="cat-grid2">
      <${TextField} label="artist" value=${d.artist} onInput=${(e) => set({ artist: e.currentTarget.value })} />
      <${TextField} label="license" value=${d.license} onInput=${(e) => set({ license: e.currentTarget.value })} />
    </div>
    <${Tags} tags=${d.tags} onChange=${(tags) => set({ tags })} />
    <${Notes} value=${d.notes} onChange=${(notes) => set({ notes })} />
    ${found && html`<div class="knob cat-field"><span class="knob-label">animation <span class="hint">a chest opening, a torch flickering</span></span>
      <div class="cat-chips">
        ${mine.map((a) => html`<button type="button" key=${a.id} class="cat-animchip"
          onClick=${() => open({ kind: "assetAnim", ownerId: found.id, typeId: a.anim_type_id })}>
          ${types.find((t) => t.id === a.anim_type_id)?.name || "?"} <${StatusTag} status=${a.status} /></button>`)}
        <${SelectBox} label="add an animation" placeholder="add an animation…" value=""
          options=${types.filter((t) => !mine.some((a) => a.anim_type_id === t.id)).map((t) => ({ value: t.id, label: t.name }))}
          onChange=${(e) => open({ kind: "assetAnim", ownerId: found.id, typeId: e.currentTarget.value })} />
      </div></div>`}
  <//>`;
}

export function ItemDrawer(props) {
  return props.drawer.kind === "background" ? html`<${BackgroundDrawer} ...${props} />` : html`<${AssetDrawer} ...${props} />`;
}
