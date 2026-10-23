"use strict";

// A character's scenes: several sprites animated together, with sound cues along the way (a sword
// swing with its swoosh). A scene is a row of the catalog like a slot, with a status of its own;
// its layers are the slots it is made of, its cues the sounds and when they start. The composed
// file is the truth: compose writes the cues, and the drawer shows them.

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { Segmented, SelectBox, TextField } from "../../ui/components.js";
import { IconPlus, IconX } from "../../ui/icons.js";
import { Drawer } from "../../ui/drawer.js";
import { Avatar, PRIORITIES, STATUS_OPTIONS, directionLabel, statusMeta } from "../../shared/catalog_status.js";
import { LinkField } from "./link_field.js";
import { useLibrary } from "./portrait.js";
import * as api from "../../lib/api.js";

const ms = (n) => `${n} ms`;
const gain = (db) => (db ? `${db > 0 ? "+" : "−"}${Math.abs(db)} dB` : "0 dB");

// Every slot of the catalog as a layer could name it: "Fox Girl · attack · right".
function slotOptions(data) {
  const types = new Map(data.anim_types.map((a) => [a.id, a.name]));
  const owners = new Map([...data.characters, ...data.assets].map((o) => [o.id, o.name]));
  return data.animations.map((a) => ({
    value: a.id,
    label: [owners.get(a.character_id || a.asset_id), types.get(a.anim_type_id), directionLabel(a.direction)].filter(Boolean).join(" · "),
  }));
}

function SceneDrawer({ data, scene, character, act, onClose }) {
  const [form, setForm] = useState({
    name: scene.name, status: scene.status, priority: scene.priority, source: scene.source,
    notes: scene.notes, layers: scene.layers.map(({ animation_id, label }) => ({ animation_id, label })),
  });
  const [label, setLabel] = useState("");
  const set = (change) => setForm((f) => ({ ...f, ...change }));
  const options = slotOptions(data);
  const named = new Map(options.map((o) => [o.value, o.label]));
  const save = () => act(api.catalog.scenes.save({
    id: scene.id, name: form.name, status: form.status, priority: form.priority, source: form.source || null,
    notes: form.notes, layers: form.layers,
  }), `${scene.name} saved`).then((ok) => ok && onClose());
  const remove = () => act(api.catalog.scenes.remove(scene.id), `removed ${scene.name}`).then((ok) => ok && onClose());
  const moveLayer = (i) => set({ layers: form.layers.filter((_, j) => j !== i) });
  const facts = [scene.length_ms && ms(scene.length_ms), `${scene.layers.length} layer${scene.layers.length === 1 ? "" : "s"}`,
    `${scene.cues.length} sound${scene.cues.length === 1 ? "" : "s"}`].filter(Boolean).join(" · ");
  return html`<${Drawer} label=${`${character.name} ${scene.name}`} title=${`${character.name} · ${scene.name}`} hint=${`scene · ${facts}`}
    lead=${html`<${Avatar} name=${character.name} />`} onClose=${onClose}
    foot=${html`<button type="button" class="btn tonal" onClick=${remove}>remove</button>
      <button type="button" class="btn filled" disabled=${!form.name.trim()} onClick=${save}>save</button>`}>
    <${TextField} label="name" value=${form.name} onInput=${(e) => set({ name: e.currentTarget.value })} />
    <div class="cat-grid2">
      <div class="knob cat-field"><span class="knob-label">status</span>
        <${SelectBox} label="status" value=${form.status} options=${STATUS_OPTIONS} onChange=${(e) => set({ status: e.currentTarget.value })} /></div>
      <div class="knob cat-field"><span class="knob-label">priority</span>
        <${Segmented} wide label="priority" value=${form.priority} onChange=${(id) => set({ priority: id })}
          options=${PRIORITIES.map((p) => [p.id, p.label])} /></div>
    </div>
    <${LinkField} label="composed file" kinds=${["animation"]} title="Choose the composed file" value=${form.source}
      onChange=${(source) => set({ source })} />
    <div class="knob cat-field"><span class="knob-label">layers <span class="hint">bottom to top</span></span>
      <div class="cat-scene-list">
        ${form.layers.map((layer, i) => html`<div key=${i} class="cat-scene-layer">
          <span class="grow">${layer.animation_id ? named.get(layer.animation_id) || "a slot" : layer.label}</span>
          ${!layer.animation_id && html`<span class="badge">no slot</span>`}
          <button type="button" class="icon-btn" aria-label="drop this layer" title="drop this layer" onClick=${() => moveLayer(i)}><${IconX} size=${11} /></button>
        </div>`)}
        <div class="cat-row">
          <${SelectBox} label="add a slot as a layer" placeholder="add a slot…" value="" searchable=${options.length > 8} options=${options}
            onChange=${(e) => set({ layers: [...form.layers, { animation_id: e.currentTarget.value, label: "" }] })} />
          <${TextField} label="" placeholder="or a name, for a sprite with no slot" value=${label} onInput=${(e) => setLabel(e.currentTarget.value)} />
          <button type="button" class="btn tonal small" disabled=${!label.trim()}
            onClick=${() => { set({ layers: [...form.layers, { animation_id: null, label: label.trim() }] }); setLabel(""); }}>add</button>
        </div>
      </div>
    </div>
    <div class="knob cat-field"><span class="knob-label">sound cues <span class="hint">written by compose's save; the file is the truth</span></span>
      ${scene.cues.length === 0
        ? html`<p class="hint">No sounds yet. Add them on compose's sound row and save it into this scene.</p>`
        : html`<div class="cat-cues" role="table" aria-label="sound cues">
            <div class="cat-cue head" role="row"><span role="columnheader">at</span><span role="columnheader">frame</span>
              <span role="columnheader">track</span><span role="columnheader">gain</span></div>
            ${scene.cues.map((cue) => html`<div key=${cue.id} class="cat-cue" role="row">
              <span role="cell" class="mono">${ms(cue.at_ms)}</span><span role="cell" class="mono">${cue.frame == null ? "" : "#" + cue.frame}</span>
              <span role="cell">♪ ${cue.label || cue.track_ref}</span><span role="cell" class="mono">${gain(cue.gain_db)}</span></div>`)}
          </div>`}
    </div>
    <label class="knob cat-field"><span class="knob-label">notes</span>
      <textarea class="cat-notes" rows="2" aria-label="notes" value=${form.notes} onInput=${(e) => set({ notes: e.currentTarget.value })}></textarea></label>
  </${Drawer}>`;
}

export function ScenesView({ data, character, act }) {
  const { byId } = useLibrary();
  const scenes = data.scenes.filter((s) => s.character_id === character.id);
  const [open, setOpen] = useState(null); // a scene's id
  const [name, setName] = useState("");
  const add = () => act(api.catalog.scenes.save({ character_id: character.id, name: name.trim() }), `added ${name.trim()}`)
    .then((made) => { if (made) { setName(""); setOpen(made.id); } });
  const shown = scenes.find((s) => s.id === open);
  return html`<div class="cat-section cat-scenes">
    <p class="hint">Several sprites animated together, with sounds along the way. A scene counts on its own, beside the slots.</p>
    ${scenes.map((scene) => {
      const meta = statusMeta(scene.status);
      const file = scene.source && scene.source.kind === "library" && scene.source.ok !== false ? byId.get(scene.source.ref) : null;
      return html`<button type="button" key=${scene.id} class=${"cat-scene-card " + meta.cls} onClick=${() => setOpen(scene.id)}>
        <span class="cat-sheet-pic checker">${file ? html`<img class="px" src=${api.library.imageUrl(file.id)} alt=${scene.name} />` : html`<span class="hint">no file</span>`}</span>
        <span class="grow cat-scene-facts">
          <span class="cat-row"><b class="grow">${scene.name}</b><span class=${"cat-status " + meta.cls}>${meta.label}</span></span>
          <span class="cat-chips">${scene.layers.map((l, i) => html`<span key=${i} class="badge">${l.label || "slot"}</span>`)}
            ${scene.cues.map((c) => html`<span key=${c.id} class="badge info">♪ ${c.label || c.track_ref}</span>`)}</span>
          ${scene.length_ms && html`<span class="cat-scene-ruler" aria-hidden="true">${scene.cues.map((c) => html`<i key=${c.id}
            style=${{ left: `${Math.min(100, (c.at_ms / scene.length_ms) * 100)}%` }}></i>`)}</span>`}
        </span>
      </button>`;
    })}
    <div class="cat-row cat-scene-add">
      <${TextField} label="" placeholder="a new scene's name, like sword swing" value=${name} onInput=${(e) => setName(e.currentTarget.value)} />
      <button type="button" class="btn tonal" disabled=${!name.trim()} onClick=${add}><${IconPlus} size=${14} /> scene</button>
      <span class="hint">or save one from compose: it offers to add itself here</span>
    </div>
    ${shown && html`<${SceneDrawer} key=${shown.id + shown.updated} data=${data} scene=${shown} character=${character} act=${act} onClose=${() => setOpen(null)} />`}
  </div>`;
}
