"use strict";

// The lists the rest of the catalog is built from: the animation types every character may need,
// the templates that require sets of them, the layer presets applied to areas, and a backup of the
// whole catalog. Each list is a row you open to edit; nothing is written until its save.

import { useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { NumberField, SelectBox, Switch, TextField } from "../../ui/components.js";
import { IconArrowUp, IconPlus, IconTrash } from "../../ui/icons.js";
import { saveBlob } from "../../lib/download.js";
import { TagRules } from "./tag_rules.js";
import * as api from "../../lib/api.js";

const CATEGORIES = ["movement", "combat", "reaction", "interaction", "emote"];
const LAYER_TYPES = ["parallax", "scene", "tileset", "skybox", "overlay"];
const whole = (value) => (String(value ?? "").trim() === "" ? null : Number(value));
const text = (value) => (value == null ? "" : String(value));

function Section({ title, hint, action, children }) {
  return html`<section class="cat-section panel">
    <div class="cat-row"><h2>${title}</h2><span class="hint">${hint}</span><span class="grow"></span>${action}</div>
    ${children}
  </section>`;
}

// ---- animation types ------------------------------------------------------------------

function AnimTypeForm({ item, act, onDone }) {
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
    <div class="knob cat-field"><span class="knob-label">category</span>
      <${SelectBox} label="category" value=${d.category} options=${CATEGORIES} onChange=${(e) => set({ category: e.currentTarget.value })} /></div>
    <${Switch} label="loops" checked=${d.loops} onChange=${() => set({ loops: !d.loops })} />
    <${NumberField} label="frames" value=${d.frames} min=${1} onInput=${(e) => set({ frames: e.currentTarget.value })} />
    <${NumberField} label="fps" value=${d.fps} min=${1} onInput=${(e) => set({ fps: e.currentTarget.value })} />
    <div class="cat-row">
      <button type="button" class="btn filled" disabled=${!d.name.trim()} onClick=${save}>save</button>
      <button type="button" class="btn text" onClick=${onDone}>cancel</button>
      ${item.id && html`<button type="button" class="btn tonal" onClick=${remove}>delete</button>`}
    </div>
  </div>`;
}

function AnimTypes({ data, act }) {
  const [editing, setEditing] = useState(null);
  const ids = data.anim_types.map((a) => a.id);
  const move = (index, by) => {
    const next = [...ids];
    [next[index], next[index + by]] = [next[index + by], next[index]];
    act(api.catalog.animTypes.reorder(next));
  };
  return html`<${Section} title="Animation types" hint="the master list every character draws from"
    action=${html`<button type="button" class="btn tonal" onClick=${() => setEditing("new")}><${IconPlus} size=${14} /> animation type</button>`}>
    ${editing === "new" && html`<${AnimTypeForm} item=${{}} act=${act} onDone=${() => setEditing(null)} />`}
    <div class="cat-rows">
      ${data.anim_types.map((a, i) => editing === a.id
        ? html`<${AnimTypeForm} key=${a.id} item=${a} act=${act} onDone=${() => setEditing(null)} />`
        : html`<div class="cat-line" key=${a.id}>
            <span><b>${a.name}</b> <span class="hint">${a.category} · ${a.loops ? "loops" : "plays once"}${a.frames ? ` · ${a.frames} frames` : ""}${a.fps ? ` at ${a.fps} fps` : ""}</span></span>
            <span class="grow"></span>
            <button type="button" class="icon-btn" title="move up" aria-label=${`move ${a.name} up`} disabled=${i === 0} onClick=${() => move(i, -1)}><${IconArrowUp} size=${14} /></button>
            <button type="button" class="btn text small" onClick=${() => setEditing(a.id)}>edit</button>
          </div>`)}
    </div>
  <//>`;
}

// ---- templates ------------------------------------------------------------------------

function TemplateForm({ data, item, act, onDone }) {
  const [d, setD] = useState({ name: item.name || "", notes: item.notes || "", anim_type_ids: item.anim_type_ids || [] });
  const toggle = (id) => setD((now) => ({ ...now,
    anim_type_ids: now.anim_type_ids.includes(id) ? now.anim_type_ids.filter((x) => x !== id) : [...now.anim_type_ids, id] }));
  const users = item.id ? data.characters.filter((c) => c.template_id === item.id).length : 0;
  const save = () =>
    act(api.catalog.templates.save({ ...(item.id ? { id: item.id } : {}), name: d.name, notes: d.notes, anim_type_ids: d.anim_type_ids }),
      users ? `saved ${d.name}; ${users} character${users === 1 ? "" : "s"} now require${users === 1 ? "s" : ""} the new set` : `saved ${d.name}`).then((ok) => ok && onDone());
  const remove = () => act(api.catalog.templates.remove(item.id), `removed ${item.name}; its characters keep their work`).then((ok) => ok && onDone());
  return html`<div class="cat-inline">
    <${TextField} label="name" value=${d.name} placeholder="Basic Enemy" onInput=${(e) => setD({ ...d, name: e.currentTarget.value })} />
    <div class="knob cat-field"><span class="knob-label">requires</span>
      <div class="cat-chips">${data.anim_types.map((a) => html`<button type="button" key=${a.id}
        class=${"fchip" + (d.anim_type_ids.includes(a.id) ? " on" : "")} aria-pressed=${d.anim_type_ids.includes(a.id)}
        onClick=${() => toggle(a.id)}>${a.name}</button>`)}</div></div>
    <div class="cat-row">
      <button type="button" class="btn filled" disabled=${!d.name.trim()} onClick=${save}>save</button>
      <button type="button" class="btn text" onClick=${onDone}>cancel</button>
      ${item.id && html`<button type="button" class="btn tonal" onClick=${remove}>delete</button>`}
      ${users > 0 && html`<span class="hint">${users} character${users === 1 ? "" : "s"} use${users === 1 ? "s" : ""} this</span>`}
    </div>
  </div>`;
}

function Templates({ data, act }) {
  const [editing, setEditing] = useState(null);
  const names = new Map(data.anim_types.map((a) => [a.id, a.name]));
  return html`<${Section} title="Requirement templates" hint="a named set of animations, applied to a character, then adjusted"
    action=${html`<button type="button" class="btn tonal" onClick=${() => setEditing("new")}><${IconPlus} size=${14} /> template</button>`}>
    ${editing === "new" && html`<${TemplateForm} data=${data} item=${{}} act=${act} onDone=${() => setEditing(null)} />`}
    ${data.templates.length === 0 && editing !== "new" && html`<p class="hint">No templates yet: "Basic Enemy = idle, walk, attack, hurt, death" saves choosing them for every enemy.</p>`}
    <div class="cat-rows">
      ${data.templates.map((t) => editing === t.id
        ? html`<${TemplateForm} key=${t.id} data=${data} item=${t} act=${act} onDone=${() => setEditing(null)} />`
        : html`<div class="cat-line" key=${t.id}>
            <span><b>${t.name}</b> <span class="hint">${t.anim_type_ids.map((id) => names.get(id)).filter(Boolean).join(", ") || "nothing yet"}</span></span>
            <span class="grow"></span>
            <button type="button" class="btn text small" onClick=${() => setEditing(t.id)}>edit</button>
          </div>`)}
    </div>
  <//>`;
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
        <div class="knob cat-field"><span class="knob-label">type</span>
          <${SelectBox} label=${`layer ${i + 1} type`} value=${l.type} options=${LAYER_TYPES} onChange=${(e) => layer(i, { type: e.currentTarget.value })} /></div>
        <button type="button" class="icon-btn" title="remove layer" aria-label=${`remove layer ${i + 1}`}
          onClick=${() => setD({ ...d, layers: d.layers.filter((_, at) => at !== i) })}><${IconTrash} size=${14} /></button>
      </div>`)}
      <button type="button" class="btn text small" onClick=${() => setD({ ...d, layers: [...d.layers, { name: "", type: "parallax" }] })}><${IconPlus} size=${13} /> layer</button>
    </div>
    <div class="cat-row">
      <button type="button" class="btn filled" disabled=${!d.name.trim()} onClick=${save}>save</button>
      <button type="button" class="btn text" onClick=${onDone}>cancel</button>
      ${item.id && html`<button type="button" class="btn tonal" onClick=${remove}>delete</button>`}
    </div>
  </div>`;
}

function Presets({ data, act }) {
  const [editing, setEditing] = useState(null);
  return html`<${Section} title="Layer presets" hint="applied to an area, they make one background to draw per layer"
    action=${html`<button type="button" class="btn tonal" onClick=${() => setEditing("new")}><${IconPlus} size=${14} /> preset</button>`}>
    ${editing === "new" && html`<${PresetForm} item=${{}} act=${act} onDone=${() => setEditing(null)} />`}
    <div class="cat-rows">
      ${data.layer_presets.map((p) => editing === p.id
        ? html`<${PresetForm} key=${p.id} item=${p} act=${act} onDone=${() => setEditing(null)} />`
        : html`<div class="cat-line" key=${p.id}>
            <span><b>${p.name}</b> <span class="hint">${p.layers.map((l) => l.name).join(", ") || "no layers"}</span></span>
            <span class="grow"></span>
            <button type="button" class="btn text small" onClick=${() => setEditing(p.id)}>edit</button>
          </div>`)}
    </div>
  <//>`;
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
  return html`<${Section} title="Backup" hint="the catalog is one file shared by every project; a dump is the same data as readable JSON">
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
