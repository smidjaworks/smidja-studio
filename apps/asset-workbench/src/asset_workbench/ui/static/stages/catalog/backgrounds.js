"use strict";

// The backgrounds each area needs: areas down the side, layers across the top, each cell the status of
// that layer in that area, in the same grid as the coverage matrix. A layer preset applied to an area
// makes one background to draw per layer; layers can also be added one by one. Variants (night, rain)
// are rows of their own, and a cell shows the lowest of them.

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { SelectBox, TextField } from "../../ui/components.js";
import { IconPlus } from "../../ui/icons.js";
import { Avatar, Ring, STATUSES, StatusTag, statusMeta } from "../../shared/catalog_status.js";
import * as api from "../../lib/api.js";
import { sizeText } from "../../lib/format.js";

const AREA_KINDS = ["level", "biome", "screen"];
const lowest = (list) => list.reduce((low, b) => (STATUSES.findIndex((s) => s.id === b.status) < STATUSES.findIndex((s) => s.id === low) ? b.status : low), "approved");

function AreaForm({ item, presets, act, onDone, onApply }) {
  const [d, setD] = useState({ name: item.name || "", kind: item.kind || "level", notes: item.notes || "" });
  const [confirming, setConfirming] = useState(false);
  // A new area stays open for editing, so its layer preset is one step away.
  const save = () =>
    act(api.catalog.areas.save({ ...(item.id ? { id: item.id } : {}), ...d }), `saved ${d.name}`).then((saved) => saved && onDone(item.id ? null : saved));
  const remove = () => act(api.catalog.areas.remove(item.id), `removed ${item.name} and its backgrounds`).then((ok) => ok && onDone());
  return html`<div class="cat-inline panel">
    <div class="cat-grid3">
      <${TextField} label="area" value=${d.name} placeholder="Whispering Woods" onInput=${(e) => setD({ ...d, name: e.currentTarget.value })} />
      <div class="knob cat-field"><span class="knob-label">kind</span>
        <${SelectBox} label="kind" value=${d.kind} options=${AREA_KINDS} onChange=${(e) => setD({ ...d, kind: e.currentTarget.value })} /></div>
      <${TextField} label="notes" value=${d.notes} onInput=${(e) => setD({ ...d, notes: e.currentTarget.value })} />
    </div>
    ${item.id && presets.length > 0 && html`<div class="knob cat-field"><span class="knob-label">make its backgrounds from a layer preset <span class="hint">one to draw per layer; layers it already has are left alone</span></span>
      <${SelectBox} label=${`apply a preset to ${item.name}`} placeholder="choose a preset…" value="" options=${presets}
        onChange=${(e) => onApply(item, e.currentTarget.value)} /></div>`}
    <div class="cat-row">
      <button type="button" class="btn filled" disabled=${!d.name.trim()} onClick=${save}>${item.id ? "save" : "add area"}</button>
      <button type="button" class="btn text" onClick=${onDone}>cancel</button>
      ${item.id && (confirming
        ? html`<button type="button" class="btn filled danger" onClick=${remove}>delete it and its backgrounds</button>`
        : html`<button type="button" class="btn tonal" onClick=${() => setConfirming(true)}>delete</button>`)}
    </div>
  </div>`;
}

export function BackgroundsTab({ data, act, open }) {
  const [editing, setEditing] = useState(null);
  const names = [];
  for (const b of [...data.backgrounds].sort((x, y) => x.depth - y.depth)) if (!names.includes(b.name)) names.push(b.name);
  const presets = data.layer_presets.map((p) => ({ value: p.id, label: p.name, detail: `${p.layers.length} layers` }));
  const apply = (area, presetId) => act(api.catalog.layerPresets.apply({ area_id: area.id, preset_id: presetId }), `layers added to ${area.name}`);
  const grid = `grid-template-columns: 220px repeat(${Math.max(names.length, 1)}, minmax(0, 1fr)) 150px; min-width: ${220 + names.length * 112 + 190}px`;

  return html`<div class="cat-page">
    <div class="cat-toolbar"><h2>Backgrounds</h2><span class="hint">what each level or area needs, layer by layer</span><span class="grow"></span>
      <button type="button" class="btn tonal" onClick=${() => setEditing("new")}><${IconPlus} size=${14} /> area</button>
      <button type="button" class="btn filled" disabled=${data.areas.length === 0} onClick=${() => open({ kind: "background", id: null })}><${IconPlus} size=${14} /> background</button></div>
    ${editing === "new" && html`<${AreaForm} item=${{}} presets=${presets} act=${act} onApply=${apply} onDone=${(saved) => setEditing(saved && saved.id ? saved.id : null)} />`}
    ${data.areas.length === 0 && editing !== "new"
      ? html`<div class="cat-empty"><div class="cat-glyph"><${IconPlus} size=${20} /></div><h2>No areas yet</h2>
          <p class="hint">An area is a level, a biome or a screen. Add one, then apply a layer preset to make the backgrounds it needs.</p>
          <button type="button" class="btn filled" onClick=${() => setEditing("new")}>add an area</button></div>`
      : html`<div class="cat-mx-wrap"><div class="cat-mx" role="table" aria-label="backgrounds">
          <div class="cat-r head" role="row" style=${grid}>
            <span role="columnheader">area</span>
            ${names.map((n) => html`<span key=${n} role="columnheader">${n}</span>`)}
            ${names.length === 0 && html`<span role="columnheader" class="hint">no layers yet</span>`}
            <span role="columnheader">done</span>
          </div>
          ${data.areas.map((area) => {
            const mine = data.backgrounds.filter((b) => b.area_id === area.id);
            const approved = mine.filter((b) => b.status === "approved").length;
            const percent = mine.length ? Math.round(100 * approved / mine.length) : 0;
            return html`<div class="cat-r" role="row" key=${area.id} style=${grid}>
              <div class="cat-who" role="rowheader">
                <${Avatar} name=${area.name} />
                <div><b>${area.name}</b>
                  <small>${area.kind} · <button type="button" class="cat-link-btn" aria-label=${`edit ${area.name}`} onClick=${() => setEditing(area.id)}>edit</button></small></div>
              </div>
              ${names.map((n) => {
                const cell = mine.filter((b) => b.name === n);
                if (cell.length === 0) return html`<div key=${n} role="cell"><button type="button" class="cat-cell add" title=${`add ${n} to ${area.name}`}
                  aria-label=${`add ${n} to ${area.name}`} onClick=${() => open({ kind: "background", id: null, areaId: area.id, name: n })}>+ add</button></div>`;
                const first = cell.find((b) => b.status !== "approved") || cell[0];
                const low = lowest(cell);
                return html`<div key=${n} role="cell"><button type="button" class=${"cat-cell " + statusMeta(low).cls + (low === "missing" && cell.some((b) => b.priority === "must") ? " must" : "")}
                  aria-label=${`${area.name} ${n}: ${statusMeta(low).label}`} onClick=${() => open({ kind: "background", id: first.id })}>
                  <${StatusTag} status=${low} />
                  <span class="hint">${cell.length > 1 ? `${cell.length} variants` : sizeText(first.w, first.h) || first.type}</span></button></div>`;
              })}
              ${names.length === 0 && html`<div></div>`}
              <div class="cat-pct" role="cell"><${Ring} percent=${percent} /><span class="mono">${approved} / ${mine.length}</span></div>
            </div>`;
          })}
        </div></div>
        ${editing && editing !== "new" && html`<${AreaForm} key=${editing} item=${data.areas.find((a) => a.id === editing)} presets=${presets} act=${act} onApply=${apply} onDone=${() => setEditing(null)} />`}
        ${data.backgrounds.length > 0 && html`<h3 class="cat-sub">All backgrounds</h3>
          <div class="cat-list-box">
            <div class="cat-bg head"><span>area</span><span>background</span><span>type</span><span>depth</span><span>size</span><span>status</span><span>priority</span></div>
            ${[...data.backgrounds].sort((a, b) => a.area_id.localeCompare(b.area_id) || a.depth - b.depth).map((b) => html`<button type="button" key=${b.id} class="cat-bg"
              onClick=${() => open({ kind: "background", id: b.id })}>
              <span class="hint">${data.areas.find((a) => a.id === b.area_id)?.name}</span>
              <span><b>${b.name}</b>${b.variant ? html` <span class="hint">${b.variant}</span>` : ""}</span>
              <span class="hint">${b.type}${b.tileable ? " · tiles" : ""}</span><span class="mono hint">${b.depth}</span>
              <span class="mono hint">${sizeText(b.w, b.h) || "-"}</span>
              <${StatusTag} status=${b.status} /><span><span class=${"pri " + b.priority}>${b.priority}</span></span>
            </button>`)}
          </div>`}`}
  </div>`;
}
