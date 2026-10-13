"use strict";

// The backgrounds each area needs: areas down the side, layers across the top, each cell the status
// of that layer in that area. A layer preset applied to an area makes one background to draw per
// layer; layers can also be added one by one. Variants (night, rain) are rows of their own, and a
// cell shows the lowest of them.

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { SelectBox, TextField } from "../../ui/components.js";
import { IconPlus } from "../../ui/icons.js";
import { StatusTag, statusMeta, STATUSES } from "../../shared/catalog_status.js";
import * as api from "../../lib/api.js";

const AREA_KINDS = ["level", "biome", "screen"];
const lowest = (list) => list.reduce((low, b) => (STATUSES.findIndex((s) => s.id === b.status) < STATUSES.findIndex((s) => s.id === low) ? b.status : low), "approved");

function AreaForm({ item, act, onDone }) {
  const [d, setD] = useState({ name: item.name || "", kind: item.kind || "level", notes: item.notes || "" });
  const [confirming, setConfirming] = useState(false);
  const save = () =>
    act(api.catalog.areas.save({ ...(item.id ? { id: item.id } : {}), ...d }), `saved ${d.name}`).then((ok) => ok && onDone());
  const remove = () => act(api.catalog.areas.remove(item.id), `removed ${item.name} and its backgrounds`).then((ok) => ok && onDone());
  return html`<div class="cat-inline panel">
    <${TextField} label="area" value=${d.name} placeholder="Forest" onInput=${(e) => setD({ ...d, name: e.currentTarget.value })} />
    <div class="knob cat-field"><span class="knob-label">kind</span>
      <${SelectBox} label="kind" value=${d.kind} options=${AREA_KINDS} onChange=${(e) => setD({ ...d, kind: e.currentTarget.value })} /></div>
    <${TextField} label="notes" value=${d.notes} onInput=${(e) => setD({ ...d, notes: e.currentTarget.value })} />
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

  return html`<div class="cat-page">
    <div class="cat-head"><h2>Backgrounds</h2><span class="hint">what each level or area needs, layer by layer</span><span class="grow"></span>
      <button type="button" class="btn tonal" onClick=${() => setEditing("new")}><${IconPlus} size=${14} /> area</button>
      <button type="button" class="btn filled" disabled=${data.areas.length === 0} onClick=${() => open({ kind: "background", id: null })}><${IconPlus} size=${14} /> background</button></div>
    ${editing === "new" && html`<${AreaForm} item=${{}} act=${act} onDone=${() => setEditing(null)} />`}
    ${data.areas.length === 0 && editing !== "new"
      ? html`<div class="cat-empty"><h2>No areas yet</h2>
          <p class="hint">An area is a level, a biome or a screen. Add one, then apply a layer preset to make the backgrounds it needs.</p>
          <button type="button" class="btn filled" onClick=${() => setEditing("new")}><${IconPlus} size=${14} /> add an area</button></div>`
      : html`<div class="cat-matrix-wrap"><table class="cat-matrix">
          <thead><tr><th class="cat-rowhead">area</th>${names.map((n) => html`<th key=${n}>${n}</th>`)}<th class="cat-done">layers</th></tr></thead>
          <tbody>${data.areas.map((area) => {
            const mine = data.backgrounds.filter((b) => b.area_id === area.id);
            const approved = mine.filter((b) => b.status === "approved").length;
            return html`<tr key=${area.id}>
              <th class="cat-rowhead" scope="row"><b>${area.name}</b><span class="hint">${area.kind}</span>
                <span class="cat-row">
                  <button type="button" class="btn text small" onClick=${() => setEditing(area.id)}>edit</button>
                  ${presets.length > 0 && html`<${SelectBox} label=${`apply a preset to ${area.name}`} placeholder="apply preset…" value=""
                    options=${presets} onChange=${(e) => apply(area, e.currentTarget.value)} />`}
                </span></th>
              ${names.map((n) => {
                const cell = mine.filter((b) => b.name === n);
                if (cell.length === 0) return html`<td key=${n}><button type="button" class="cat-cell cat-add" title=${`add ${n} to ${area.name}`}
                  aria-label=${`add ${n} to ${area.name}`} onClick=${() => open({ kind: "background", id: null, areaId: area.id, name: n })}><span class="hint">+</span></button></td>`;
                const first = cell.find((b) => b.status !== "approved") || cell[0];
                return html`<td key=${n}><button type="button" class="cat-cell" aria-label=${`${area.name} ${n}: ${statusMeta(lowest(cell)).label}`}
                  onClick=${() => open({ kind: "background", id: first.id })}>
                  <${StatusTag} status=${lowest(cell)} full=${true} />
                  ${cell.length > 1 && html`<span class="hint">${cell.length} variants</span>`}</button></td>`;
              })}
              <td class="cat-done"><span class="cat-pct"><span class="bar"><i style=${`width:${mine.length ? Math.round(100 * approved / mine.length) : 0}%`}></i></span>
                <span class="mono">${approved} / ${mine.length}</span></span></td>
            </tr>`;
          })}</tbody>
        </table></div>
        ${editing && editing !== "new" && html`<${AreaForm} key=${editing} item=${data.areas.find((a) => a.id === editing)} act=${act} onDone=${() => setEditing(null)} />`}
        ${data.backgrounds.length > 0 && html`<h3 class="cat-sub">All backgrounds</h3>
          <div class="cat-matrix-wrap"><table class="cat-table">
            <thead><tr><th>area</th><th>background</th><th>type</th><th>depth</th><th>size</th><th>status</th><th>priority</th></tr></thead>
            <tbody>${[...data.backgrounds].sort((a, b) => a.area_id.localeCompare(b.area_id) || a.depth - b.depth).map((b) => html`<tr key=${b.id} class="cat-click" tabindex="0"
              onClick=${() => open({ kind: "background", id: b.id })} onKeyDown=${(e) => { if (e.key === "Enter") open({ kind: "background", id: b.id }); }}>
              <td>${data.areas.find((a) => a.id === b.area_id)?.name}</td>
              <td><b>${b.name}</b>${b.variant ? html` <span class="hint">${b.variant}</span>` : ""}</td>
              <td>${b.type}${b.tileable ? " · tiles" : ""}</td><td class="mono">${b.depth}</td>
              <td class="mono">${b.w && b.h ? `${b.w}×${b.h}` : "-"}</td>
              <td><${StatusTag} status=${b.status} /></td><td><span class=${"pri " + b.priority}>${b.priority}</span></td>
            </tr>`)}</tbody></table></div>`}`}
  </div>`;
}
