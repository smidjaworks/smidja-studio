"use strict";

// Everything that is not a character or a background: props, items, pickups, projectiles, UI,
// icons, effects. The types are a tree you edit (Sprite > Prop > Furniture), each with the status
// a new asset of that type starts as; the assets are filed under them.

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { SelectBox } from "../../ui/select.js";
import { TextField } from "../../ui/fields.js";
import { IconPlus } from "../../ui/icons.js";
import { Avatar, STATUS_OPTIONS, StatusTag } from "../../shared/catalog_status.js";
import { typePath } from "./item_drawer.js";
import * as api from "../../lib/api.js";
import { sizeText } from "../../lib/format.js";
import { ConfirmButton, Field, FormActions, usedBy } from "./fields.js";
import { EmptyState, NoMatch } from "../../ui/empty.js";
import { PageHead } from "../../ui/page_head.js";

// The ids of a type and everything under it.
function within(types, id) {
  const found = new Set([id]);
  for (let grew = true; grew; ) {
    grew = false;
    for (const t of types) if (t.parent_id && found.has(t.parent_id) && !found.has(t.id)) { found.add(t.id); grew = true; }
  }
  return found;
}

function TypeForm({ data, item, parentId, act, onDone }) {
  const [d, setD] = useState({ name: item.name || "", default_status: item.default_status || "missing", parent_id: item.id ? item.parent_id || "" : parentId || "" });
  const blocked = item.id ? within(data.asset_types, item.id) : new Set();
  const save = () =>
    act(api.catalog.assetTypes.save({ ...(item.id ? { id: item.id } : {}), name: d.name, default_status: d.default_status, parent_id: d.parent_id || null }),
      `saved ${d.name}`).then((ok) => ok && onDone());
  const remove = () =>
    act(api.catalog.assetTypes.remove(item.id), `removed ${item.name} and the types under it; its assets keep their place without a type`).then((ok) => ok && onDone());
  return html`<div class="cat-inline panel">
    <${TextField} label="type" value=${d.name} placeholder="Lanterns" onInput=${(e) => setD({ ...d, name: e.currentTarget.value })} />
    <${Field} label="sits under">
      <${SelectBox} label="sits under" value=${d.parent_id} placeholder="top level"
        options=${[{ value: "", label: "top level" }, ...data.asset_types.filter((t) => !blocked.has(t.id)).map((t) => ({ value: t.id, label: typePath(data.asset_types, t.id) }))]}
        onChange=${(e) => setD({ ...d, parent_id: e.currentTarget.value })} /><//>
    <${Field} label="a new asset starts as">
      <${SelectBox} label="default status" value=${d.default_status} options=${STATUS_OPTIONS} onChange=${(e) => setD({ ...d, default_status: e.currentTarget.value })} /><//>
    <${FormActions} canSave=${d.name.trim()} saveLabel=${item.id ? "save" : "add type"} onSave=${save} onCancel=${onDone}>
      ${item.id && html`<${ConfirmButton} what="this asset type" onConfirm=${remove} used=${usedBy([
        [data.assets.filter((a) => within(data.asset_types, item.id).has(a.type_id)).length, "asset"],
      ])} />`}
    <//>
  </div>`;
}

function TypeTree({ data, chosen, onChoose, onEdit }) {
  const children = (parent) => data.asset_types.filter((t) => (t.parent_id || null) === parent);
  const count = (id) => data.assets.filter((a) => within(data.asset_types, id).has(a.type_id)).length;
  const branch = (parent, depth) => children(parent).map((t) => html`<div key=${t.id}>
    <div class=${"cat-node" + (chosen === t.id ? " on" : "")} style=${`padding-left:${8 + depth * 14}px`}>
      <button type="button" class="cat-nodebtn" aria-pressed=${chosen === t.id} onClick=${() => onChoose(chosen === t.id ? "" : t.id)}>
        <span>${t.name}</span><span class="n mono">${count(t.id)}</span></button>
      <button type="button" class="btn text small" aria-label=${`edit ${t.name}`} onClick=${() => onEdit(t.id)}>edit</button>
    </div>
    ${branch(t.id, depth + 1)}
  </div>`);
  return html`<div class="panel cat-tree" role="tree" aria-label="asset types">${branch(null, 0)}</div>`;
}

export function AssetsTab({ data, act, open }) {
  const [chosen, setChosen] = useState("");
  const [editing, setEditing] = useState(null); // a type id, or "new"
  const [query, setQuery] = useState("");
  const scope = chosen ? within(data.asset_types, chosen) : null;
  const needle = query.trim().toLowerCase();
  const shown = data.assets.filter((a) => (!scope || scope.has(a.type_id))
    && (!needle || `${a.name} ${a.tags.join(" ")}`.toLowerCase().includes(needle)));

  return html`<div class="cat-page cat-split">
    <div class="cat-list">
      <div class="cat-row"><h2>types</h2><span class="grow"></span>
        <button type="button" class="btn tonal" onClick=${() => setEditing("new")}><${IconPlus} size="md" /> type</button></div>
      ${editing === "new" && html`<${TypeForm} data=${data} item=${{}} parentId=${chosen} act=${act} onDone=${() => setEditing(null)} />`}
      ${editing && editing !== "new" && html`<${TypeForm} key=${editing} data=${data} item=${data.asset_types.find((t) => t.id === editing)} act=${act} onDone=${() => setEditing(null)} />`}
      <${TypeTree} data=${data} chosen=${chosen} onChoose=${setChosen} onEdit=${setEditing} />
      <p class="hint">Pick a type to list only what is filed under it. New assets start with their type's status.</p>
    </div>
    <div class="cat-main">
      <${PageHead} title="assets" hint=${chosen ? typePath(data.asset_types, chosen) : "everything that is not a character or a background"}>
        <${TextField} bare type="search" className="plib-search" label="search assets" placeholder="search" value=${query} onInput=${(e) => setQuery(e.currentTarget.value)} />
        <span class="grow"></span>
        <button type="button" class="btn filled" onClick=${() => open({ kind: "asset", id: null, typeId: chosen })}><${IconPlus} size="md" /> asset</button><//>
      ${data.assets.length === 0
        ? html`<${EmptyState} icon=${IconPlus} title="no assets yet"
            action=${html`<button type="button" class="btn filled" onClick=${() => open({ kind: "asset", id: null, typeId: chosen })}>add an asset</button>`}>Props,
            items, pickups, projectiles, UI, icons and effects the game needs. Add the first one.<//>`
        : shown.length === 0 ? html`<${NoMatch} inline title=${needle ? `no asset matches “${query.trim()}”` : "no asset of this type"}
            clear=${`clear filters, show all ${data.assets.length}`} onClear=${() => { setQuery(""); setChosen(""); }}>${needle
              ? "The search hides every asset." : "Pick another type, or add one of this type."}<//>`
        : html`<div class="cat-list-box">
            <div class="cat-at head"><span>asset</span><span>type</span><span>size</span><span>animation</span><span>status</span><span>priority</span></div>
            ${shown.map((a) => {
              const moving = data.animations.filter((n) => n.asset_id === a.id);
              return html`<button type="button" key=${a.id} class="cat-at" onClick=${() => open({ kind: "asset", id: a.id })}>
                <span class="who"><${Avatar} name=${a.name} size="s" /><span><b>${a.name}</b>${a.tags.length > 0 && html` <span class="hint">${a.tags.join(", ")}</span>`}</span></span>
                <span class="hint">${typePath(data.asset_types, a.type_id) || "-"}</span>
                <span class="mono hint">${sizeText(a.w, a.h) || "-"}</span>
                <span class="hint">${moving.length ? `${moving.filter((n) => n.status === "approved").length} / ${moving.length} approved` : "-"}</span>
                <${StatusTag} status=${a.status} /><span><span class=${"pri " + a.priority}>${a.priority}</span></span>
              </button>`;
            })}
          </div>`}
    </div>
  </div>`;
}
