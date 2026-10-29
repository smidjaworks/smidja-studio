"use strict";

// The lists the rest of the catalog is built from: the animation types every character may need,
// the templates that require sets of them, the layer presets applied to areas, and a backup of the
// whole catalog. Each list is a row you open to edit; nothing is written until its save.

import { useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { Switch } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { NumberField, TextField } from "../../ui/fields.js";
import { IconArrowUp, IconPlus, IconTrash } from "../../ui/icons.js";
import { saveBlob } from "../../lib/download.js";
import { TagRules } from "./tag_rules.js";
import * as api from "../../lib/api.js";
import { Chip } from "../../ui/chip.js";
import { plural } from "../../lib/format.js";
import { ConfirmButton, EditableList, Field, FormActions, usedBy } from "./fields.js";
import { LAYER_TYPES } from "../../shared/catalog_status.js";
import { text, whole } from "./state.js";

const CATEGORIES = ["movement", "combat", "reaction", "interaction", "emote"];

function Section({ title, hint, children }) {
  return html`<section class="cat-section panel">
    <div class="cat-row"><h2>${title}</h2><span class="hint">${hint}</span></div>
    ${children}
  </section>`;
}

// ---- animation types ------------------------------------------------------------------

function AnimTypeForm({ data, item, act, onDone }) {
  const [d, setD] = useState({ name: item.name || "", category: item.category || "movement", loops: item.loops ?? true,
    frames: text(item.frames), fps: text(item.fps) });
  const set = (change) => setD((now) => ({ ...now, ...change }));
  const save = () =>
    act(api.catalog.animTypes.save({ ...(item.id ? { id: item.id } : {}), name: d.name, category: d.category, loops: d.loops,
      frames: whole(d.frames), fps: whole(d.fps) }), `saved ${d.name}`).then((ok) => ok && onDone());
  const remove = () =>
    act(api.catalog.animTypes.remove(item.id), `removed ${item.name}; it is gone from every template and character`).then((ok) => ok && onDone());
  return html`<div class="cat-inline">
    <${TextField} label="name" value=${d.name} onInput=${(e) => set({ name: e.currentTarget.value })} />
    <${Field} label="category">
      <${SelectBox} label="category" value=${d.category} options=${CATEGORIES} onChange=${(e) => set({ category: e.currentTarget.value })} /><//>
    <${Switch} label="loops" checked=${d.loops} onChange=${() => set({ loops: !d.loops })} />
    <${NumberField} label="frames" value=${d.frames} min=${1} onInput=${(e) => set({ frames: e.currentTarget.value })} />
    <${NumberField} label="fps" value=${d.fps} min=${1} onInput=${(e) => set({ fps: e.currentTarget.value })} />
    <${FormActions} canSave=${d.name.trim()} onSave=${save} onCancel=${onDone}>
      ${item.id && html`<${ConfirmButton} what="this animation type" onConfirm=${remove} used=${usedBy([
        [data.animations.filter((a) => a.anim_type_id === item.id).length, "animation"],
        [data.templates.filter((t) => t.anim_type_ids.includes(item.id)).length, "template"],
      ])} />`}
    <//>
  </div>`;
}

function AnimTypes({ data, act }) {
  const ids = data.anim_types.map((a) => a.id);
  const move = (index, by) => {
    const next = [...ids];
    [next[index], next[index + by]] = [next[index + by], next[index]];
    act(api.catalog.animTypes.reorder(next));
  };
  return html`<${EditableList} title="animation types" hint="the master list every character draws from" add="animation type"
    items=${data.anim_types} Form=${AnimTypeForm} formProps=${{ data, act }}
    line=${(a) => html`<b>${a.name}</b> <span class="hint">${a.category} · ${a.loops ? "loops" : "plays once"}${a.frames ? ` · ${a.frames} frames` : ""}${a.fps ? ` at ${a.fps} fps` : ""}</span>`}
    tools=${(a, i) => html`<button type="button" class="icon-btn" title="move up" aria-label=${`move ${a.name} up`} disabled=${i === 0} onClick=${() => move(i, -1)}><${IconArrowUp} size="md" /></button>`} />`;
}

// ---- templates ------------------------------------------------------------------------

function TemplateForm({ data, item, act, onDone }) {
  const [d, setD] = useState({ name: item.name || "", notes: item.notes || "", anim_type_ids: item.anim_type_ids || [] });
  const toggle = (id) => setD((now) => ({ ...now,
    anim_type_ids: now.anim_type_ids.includes(id) ? now.anim_type_ids.filter((x) => x !== id) : [...now.anim_type_ids, id] }));
  const users = item.id ? data.characters.filter((c) => c.template_id === item.id).length : 0;
  const save = () =>
    act(api.catalog.templates.save({ ...(item.id ? { id: item.id } : {}), name: d.name, notes: d.notes, anim_type_ids: d.anim_type_ids }),
      users ? `saved ${d.name}; ${plural(users, "character")} now require${users === 1 ? "s" : ""} the new set` : `saved ${d.name}`).then((ok) => ok && onDone());
  const remove = () => act(api.catalog.templates.remove(item.id), `removed ${item.name}; its characters keep their work`).then((ok) => ok && onDone());
  return html`<div class="cat-inline">
    <${TextField} label="name" value=${d.name} placeholder="Basic Enemy" onInput=${(e) => setD({ ...d, name: e.currentTarget.value })} />
    <${Field} label="requires">
      <div class="cat-chips">${data.anim_types.map((a) => html`<${Chip} key=${a.id} on=${d.anim_type_ids.includes(a.id)}
        onClick=${() => toggle(a.id)}>${a.name}<//>`)}</div><//>
    <${FormActions} canSave=${d.name.trim()} onSave=${save} onCancel=${onDone}>
      ${item.id && html`<${ConfirmButton} what="this template" onConfirm=${remove} used=${usedBy([[users, "character"]])} />`}
    <//>
  </div>`;
}

function Templates({ data, act }) {
  const names = new Map(data.anim_types.map((a) => [a.id, a.name]));
  return html`<${EditableList} title="requirement templates" hint="a named set of animations, applied to a character, then adjusted" add="template"
    items=${data.templates} Form=${TemplateForm} formProps=${{ data, act }}
    empty=${'"Basic Enemy = idle, walk, attack, hurt, death" saves choosing them for every enemy.'}
    line=${(t) => html`<b>${t.name}</b> <span class="hint">${t.anim_type_ids.map((id) => names.get(id)).filter(Boolean).join(", ") || "nothing yet"}</span>`} />`;
}

// ---- layer presets ----------------------------------------------------------------------

function PresetForm({ item, act, onDone }) {
  const [d, setD] = useState({ name: item.name || "", layers: (item.layers || []).map((l) => ({ name: l.name, type: l.type })) });
  const layer = (i, change) => setD((now) => ({ ...now, layers: now.layers.map((l, at) => (at === i ? { ...l, ...change } : l)) }));
  const save = () =>
    act(api.catalog.layerPresets.save({ ...(item.id ? { id: item.id } : {}), name: d.name, layers: d.layers.filter((l) => l.name.trim()) }),
      `saved ${d.name}`).then((ok) => ok && onDone());
  const remove = () => act(api.catalog.layerPresets.remove(item.id), `removed ${item.name}; areas keep the layers already made`).then((ok) => ok && onDone());
  return html`<div class="cat-inline">
    <${TextField} label="name" value=${d.name} placeholder="Parallax forest" onInput=${(e) => setD({ ...d, name: e.currentTarget.value })} />
    <div class="cat-layers">
      ${d.layers.map((l, i) => html`<div class="cat-row" key=${i}>
        <${TextField} label=${`layer ${i + 1}`} value=${l.name} onInput=${(e) => layer(i, { name: e.currentTarget.value })} />
        <${Field} label="type">
          <${SelectBox} label=${`layer ${i + 1} type`} value=${l.type} options=${LAYER_TYPES} onChange=${(e) => layer(i, { type: e.currentTarget.value })} /><//>
        <button type="button" class="icon-btn" title="remove layer" aria-label=${`remove layer ${i + 1}`}
          onClick=${() => setD({ ...d, layers: d.layers.filter((_, at) => at !== i) })}><${IconTrash} size="md" /></button>
      </div>`)}
      <button type="button" class="btn text small" onClick=${() => setD({ ...d, layers: [...d.layers, { name: "", type: "parallax" }] })}><${IconPlus} size="sm" /> layer</button>
    </div>
    <${FormActions} canSave=${d.name.trim()} onSave=${save} onCancel=${onDone}>
      ${item.id && html`<${ConfirmButton} what="this preset" onConfirm=${remove} />`}
    <//>
  </div>`;
}

function Presets({ data, act }) {
  return html`<${EditableList} title="layer presets" hint="applied to an area, they make one background to draw per layer" add="preset"
    items=${data.layer_presets} Form=${PresetForm} formProps=${{ act }}
    line=${(p) => html`<b>${p.name}</b> <span class="hint">${p.layers.map((l) => l.name).join(", ") || "no layers"}</span>`} />`;
}

// ---- backup -----------------------------------------------------------------------------

function Backup({ data, act }) {
  const file = useRef(null);
  const [pending, setPending] = useState(null);
  const has = data.summary.characters + data.summary.areas + data.summary.assets > 0;
  const download = () =>
    act(api.catalog.dump().then((doc) => saveBlob(new Blob([JSON.stringify(doc, null, 2)], { type: "application/json" }), "catalog-backup.json"), undefined));
  const choose = (event) => {
    const picked = event.currentTarget.files[0];
    event.currentTarget.value = "";
    if (!picked) return;
    picked.text().then((raw) => {
      let doc;
      try { doc = JSON.parse(raw); } catch (error) { return act(Promise.reject(new Error("that file is not JSON"))); }
      return has ? setPending(doc) : act(api.catalog.restore(doc), "restored the catalog");
    });
  };
  return html`<${Section} title="backup" hint="the catalog is the game's own file; a dump is the same data as readable JSON">
    <div class="cat-row">
      <button type="button" class="btn tonal" onClick=${download}>download a backup</button>
      <button type="button" class="btn tonal" onClick=${() => file.current && file.current.click()}>restore from a backup…</button>
      <input ref=${file} type="file" accept="application/json,.json" hidden aria-label="backup file" onChange=${choose} />
    </div>
    ${pending && html`<div class="cat-confirm" role="alert">
      <span>Replace everything in this catalog with the backup? What is here now is lost.</span>
      <button type="button" class="btn filled danger" onClick=${() => act(api.catalog.restore(pending, true), "restored the catalog").then(() => setPending(null))}>replace it</button>
      <button type="button" class="btn text" onClick=${() => setPending(null)}>keep what is here</button>
    </div>`}
  <//>`;
}

export function SetupTab(props) {
  return html`<div class="cat-page cat-stack">
    <${AnimTypes} ...${props} /><${Templates} ...${props} /><${Presets} ...${props} /><${TagRules} ...${props} /><${Backup} ...${props} />
  </div>`;
}
