"use strict";

// The editor for one cell of the matrix: one animation of one character (or of an asset), every
// direction it has. Directions are picked first and what is typed applies to the picked ones, so a
// whole cell is set at once and a single direction by itself. Nothing is written until save.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { NumberField, SelectBox } from "../../ui/components.js";
import { IconX } from "../../ui/icons.js";
import { PRIORITIES, STATUS_OPTIONS, StatusTag, directionLabel } from "../../shared/catalog_status.js";
import { LinkField } from "./link_field.js";
import * as api from "../../lib/api.js";

const DIRECTION_NAMES = {
  1: [""],
  2: ["left", "right"],
  4: ["up", "down", "left", "right"],
  8: ["up", "up_right", "right", "down_right", "down", "down_left", "left", "up_left"],
};

const text = (value) => (value == null ? "" : String(value));
const whole = (value) => (String(value).trim() === "" ? null : Number(value));

export function CellDrawer({ data, drawer, act, onClose }) {
  const isAsset = drawer.kind === "assetAnim";
  const owner = isAsset ? data.assets.find((a) => a.id === drawer.ownerId) : data.characters.find((c) => c.id === drawer.ownerId);
  const type = data.anim_types.find((a) => a.id === drawer.typeId);
  const directions = isAsset ? [""] : DIRECTION_NAMES[owner?.directions] || [""];
  const rows = Object.fromEntries(
    data.animations.filter((a) => a.anim_type_id === drawer.typeId && (isAsset ? a.asset_id : a.character_id) === drawer.ownerId)
      .map((a) => [a.direction, a])
  );
  const [picked, setPicked] = useState(directions);
  const first = rows[picked[0]] || {};
  const [form, setForm] = useState({
    status: first.status || "planned", priority: first.priority || "must", frames: text(first.frames ?? type?.frames),
    fps: text(first.fps ?? type?.fps), frame_w: text(first.frame_w), frame_h: text(first.frame_h),
    source: first.source || null, notes: first.notes || "",
  });
  const [history, setHistory] = useState([]);
  const set = (change) => setForm((f) => ({ ...f, ...change }));

  useEffect(() => {
    const onKey = (event) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const lead = rows[picked[0]];
  useEffect(() => {
    if (!lead) { setHistory([]); return; }
    api.catalog.history("animation", lead.id).then((d) => setHistory(d.history)).catch(() => setHistory([]));
  }, [lead && lead.id, lead && lead.status]);

  if (!owner || !type) return null;
  const toggle = (name) => setPicked((now) => (now.includes(name) ? now.filter((d) => d !== name) : [...now, name]));
  const save = () =>
    act(api.catalog.animations.save({
      ...(isAsset ? { asset_id: owner.id } : { character_id: owner.id }),
      anim_type_id: type.id, directions: picked,
      status: form.status, priority: form.priority, frames: whole(form.frames), fps: whole(form.fps),
      frame_w: whole(form.frame_w), frame_h: whole(form.frame_h), source: form.source || null, notes: form.notes,
    }), `${owner.name} · ${type.name} saved`).then((ok) => { if (ok) onClose(); });
  const reset = () =>
    act(Promise.all(picked.filter((d) => rows[d]).map((d) => api.catalog.animations.remove(rows[d].id))),
      "set back to missing").then((ok) => { if (ok) onClose(); });
  const word = (d) => directionLabel(d) || "single direction";

  return html`<aside class="cat-drawer" role="dialog" aria-label=${`${owner.name} ${type.name}`}>
    <div class="cat-drawer-head">
      <div><h2>${owner.name} · ${type.name}</h2>
        <div class="hint">${isAsset ? "asset" : owner.role} · ${type.loops ? "loops" : "plays once"}${type.frames ? ` · suggested ${type.frames} frames` : ""}${type.fps ? ` at ${type.fps} fps` : ""}</div>
      </div>
      <button type="button" class="icon-btn" title="close" aria-label="close" onClick=${onClose}><${IconX} size=${15} /></button>
    </div>
    <div class="cat-drawer-body">
      ${directions.length > 1 && html`<div class="knob cat-field">
        <span class="knob-label">directions <span class="hint">pick the ones this change is for</span></span>
        <div class="cat-dirs">
          ${directions.map((d) => html`<button type="button" key=${d} class=${"cat-dir" + (picked.includes(d) ? " on" : "")}
            aria-pressed=${picked.includes(d)} onClick=${() => toggle(d)}>
            <span>${word(d)}</span><${StatusTag} status=${rows[d] ? rows[d].status : "missing"} /></button>`)}
        </div>
        <div class="cat-row">
          <button type="button" class="fchip" onClick=${() => setPicked(directions)}>all</button>
          <button type="button" class="fchip" onClick=${() => setPicked([])}>none</button>
        </div>
      </div>`}
      <div class="cat-grid2">
        <div class="knob cat-field"><span class="knob-label">status</span>
          <${SelectBox} label="status" value=${form.status} options=${STATUS_OPTIONS} onChange=${(e) => set({ status: e.currentTarget.value })} /></div>
        <div class="knob cat-field"><span class="knob-label">priority</span>
          <div class="fseg" role="group" aria-label="priority">
            ${PRIORITIES.map((p) => html`<button type="button" key=${p.id} class=${form.priority === p.id ? "on" : ""}
              aria-pressed=${form.priority === p.id} onClick=${() => set({ priority: p.id })}>${p.label}</button>`)}
          </div></div>
        <${NumberField} label="frames" value=${form.frames} min=${1} onInput=${(e) => set({ frames: e.currentTarget.value })} />
        <${NumberField} label="fps" value=${form.fps} min=${1} onInput=${(e) => set({ fps: e.currentTarget.value })} />
        <${NumberField} label="frame width" value=${form.frame_w} min=${1} unit="px" stepper=${false} onInput=${(e) => set({ frame_w: e.currentTarget.value })} />
        <${NumberField} label="frame height" value=${form.frame_h} min=${1} unit="px" stepper=${false} onInput=${(e) => set({ frame_h: e.currentTarget.value })} />
      </div>
      <${LinkField} label="source" value=${form.source} onChange=${(source) => set({ source })} />
      <label class="knob cat-field"><span class="knob-label">notes</span>
        <textarea class="cat-notes" rows="3" aria-label="notes" value=${form.notes}
          onInput=${(e) => set({ notes: e.currentTarget.value })}></textarea></label>
      ${history.length > 0 && html`<div class="cat-history"><span class="knob-label">history</span>
        ${history.slice(0, 5).map((h) => html`<div key=${h.id} class="hint">${h.at.slice(0, 10)} · ${h.from_status.replace("_", " ")} to ${h.to_status.replace("_", " ")}</div>`)}</div>`}
    </div>
    <div class="cat-drawer-foot">
      <button type="button" class="btn tonal" disabled=${!picked.some((d) => rows[d])} onClick=${reset}>reset to missing</button>
      <button type="button" class="btn filled" disabled=${picked.length === 0} onClick=${save}>save${picked.length > 1 ? ` ${picked.length} directions` : ""}</button>
    </div>
  </aside>`;
}
