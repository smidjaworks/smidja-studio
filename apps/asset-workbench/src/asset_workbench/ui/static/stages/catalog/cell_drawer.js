"use strict";

// The editor for one cell of the matrix: one animation of one character (or of an asset), every
// direction it has. The directions are a compass around the character: pick the ones this change is
// for, and what is typed applies to those, so a whole cell is set at once and one direction by itself.
// Nothing is written until save.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { NumberField, Segmented, SelectBox } from "../../ui/components.js";
import { Avatar, PRIORITIES, STAGES, STATUS_OPTIONS, directionLabel, nextStage, stagesOf, statusMeta } from "../../shared/catalog_status.js";
import { LinkField } from "./link_field.js";
import * as api from "../../lib/api.js";
import { Chip } from "../../ui/chip.js";
import { Drawer } from "../../ui/drawer.js";

// Compass order, clockwise from up (the server's order); the layout puts each one where it points.
const COMPASS = {
  1: [[""]],
  2: [["left", null, "right"]],
  4: [[null, "up", null], ["left", null, "right"], [null, "down", null]],
  8: [["up_left", "up", "up_right"], ["left", null, "right"], ["down_left", "down", "down_right"]],
};
const ORDER = ["", "up", "up_right", "right", "down_right", "down", "down_left", "left", "up_left"];

const text = (value) => (value == null ? "" : String(value));
// A slot's file as the link field shows it: a library entry, with whether it is still there.
const fileLink = (ref, ok) => (ref ? { kind: "library", ref, ok } : null);
// The picked directions' one file, or "mixed" when they point at different ones.
function shared(rows, field) {
  const refs = [...new Set(rows.map((r) => (r && r[field]) || ""))];
  return refs.length > 1 ? "mixed" : refs[0] || "";
}
const whole = (value) => (String(value).trim() === "" ? null : Number(value));

function Compass({ name, layout, rows, picked, onToggle }) {
  return html`<div class=${"cat-compass n" + layout.flat().filter(Boolean).length} role="group" aria-label="directions">
    ${layout.flat().map((d, i) => d === null
      ? html`<span key=${i} class="center">${i === 4 && html`<${Avatar} name=${name} size="s" />`}</span>`
      : html`<button type="button" key=${d} class=${"cat-dir" + (picked.includes(d) ? " on" : "")}
          aria-pressed=${picked.includes(d)} onClick=${() => onToggle(d)}>
          <span>${directionLabel(d) || "single direction"}</span>
          <i class=${"dot " + statusMeta(rows[d] ? rows[d].status : "missing").cls}></i></button>`)}
  </div>`;
}

export function CellDrawer({ data, drawer, act, onClose, onOpenSet }) {
  const isAsset = drawer.kind === "assetAnim";
  const owner = isAsset ? data.assets.find((a) => a.id === drawer.ownerId) : data.characters.find((c) => c.id === drawer.ownerId);
  const type = data.anim_types.find((a) => a.id === drawer.typeId);
  const layout = COMPASS[isAsset ? 1 : owner?.directions] || COMPASS[1];
  const directions = layout.flat().filter((d) => d !== null).sort((a, b) => ORDER.indexOf(a) - ORDER.indexOf(b));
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
  // The files are sent only once changed, so a save of several directions keeps each one's own.
  const [files, setFiles] = useState({});
  const [history, setHistory] = useState([]);
  const set = (change) => setForm((f) => ({ ...f, ...change }));

  const lead = rows[picked[0]];
  useEffect(() => {
    if (!lead) { setHistory([]); return; }
    api.catalog.history("animation", lead.id).then((d) => setHistory(d.history)).catch(() => setHistory([]));
  }, [lead && lead.id, lead && lead.status]);

  if (!owner || !type) return null;
  const toggle = (name) => setPicked((now) => (now.includes(name) ? now.filter((d) => d !== name) : [...now, name]));
  // The stages of the frame set the picked directions are linked to, as saved (not as being edited).
  const savedRows = picked.map((d) => rows[d]).filter(Boolean);
  const stages = stagesOf(savedRows);
  const next = nextStage(stages);
  const everyStage = stages && STAGES.every((st) => stages[st.id]);
  const lead0 = savedRows.find((r) => r.source && r.source.stages);
  const save = (status = form.status) =>
    act(api.catalog.animations.save({
      ...(isAsset ? { asset_id: owner.id } : { character_id: owner.id }),
      anim_type_id: type.id, directions: picked,
      status, priority: form.priority, frames: whole(form.frames), fps: whole(form.fps),
      frame_w: whole(form.frame_w), frame_h: whole(form.frame_h), source: form.source || null, notes: form.notes,
      ...files,
    }), `${owner.name} · ${type.name} saved`).then((ok) => { if (ok) onClose(); });
  const reset = () =>
    act(Promise.all(picked.filter((d) => rows[d]).map((d) => api.catalog.animations.remove(rows[d].id))),
      "set back to missing").then((ok) => { if (ok) onClose(); });
  const notApproved = directions.filter((d) => !rows[d] || rows[d].status !== "approved");

  const hint = `${isAsset ? "asset" : owner.role} · ${type.loops ? "loops" : "plays once"}${type.frames ? ` · suggested ${type.frames} frames` : ""}${type.fps ? ` at ${type.fps} fps` : ""}`;
  return html`<${Drawer} label=${`${owner.name} ${type.name}`} title=${`${owner.name} · ${type.name}`} hint=${hint}
    lead=${html`<${Avatar} name=${owner.name} />`} onClose=${onClose}
    foot=${html`
      <button type="button" class="btn tonal" disabled=${!picked.some((d) => rows[d])} onClick=${reset}>reset to missing</button>
      <button type="button" class="btn filled" disabled=${picked.length === 0} onClick=${() => save()}>save${picked.length > 1 ? ` ${picked.length} directions` : ""}</button>`}>
      ${directions.length > 1 && html`<div class="knob cat-field">
        <span class="knob-label">directions <span class="hint">pick the ones this change is for</span></span>
        <div class="cat-compass-row">
          <${Compass} name=${owner.name} layout=${layout} rows=${rows} picked=${picked} onToggle=${toggle} />
          <div class="cat-quick">
            <${Chip} onClick=${() => setPicked(directions)}>all ${directions.length}<//>
            <${Chip} on=${notApproved.length === picked.length && notApproved.every((d) => picked.includes(d))}
              disabled=${notApproved.length === 0} onClick=${() => setPicked(notApproved)}>not approved<//>
            <${Chip} onClick=${() => setPicked([])}>none<//>
            <span class="hint"><b>${picked.length}</b> of ${directions.length} picked</span>
          </div>
        </div>
      </div>`}
      <div class="cat-grid2">
        <div class="knob cat-field"><span class="knob-label">status</span>
          <${SelectBox} label="status" value=${form.status} options=${STATUS_OPTIONS} onChange=${(e) => set({ status: e.currentTarget.value })} /></div>
        <div class="knob cat-field"><span class="knob-label">priority</span>
          <${Segmented} wide label="priority" value=${form.priority} onChange=${(id) => set({ priority: id })}
            options=${PRIORITIES.map((p) => [p.id, p.label])} /></div>
        <${NumberField} label="frames" value=${form.frames} min=${1} onInput=${(e) => set({ frames: e.currentTarget.value })} />
        <${NumberField} label="fps" value=${form.fps} min=${1} onInput=${(e) => set({ fps: e.currentTarget.value })} />
        <${NumberField} label="frame width" value=${form.frame_w} min=${1} unit="px" stepper=${false} onInput=${(e) => set({ frame_w: e.currentTarget.value })} />
        <${NumberField} label="frame height" value=${form.frame_h} min=${1} unit="px" stepper=${false} onInput=${(e) => set({ frame_h: e.currentTarget.value })} />
      </div>
      <${LinkField} label="source" value=${form.source} onChange=${(source) => set({ source })} />
      ${[["sheet_ref", "sheet_ok", "sheet", ["sheet"]], ["anim_ref", "anim_ok", "animation", ["animation"]]].map(([field, okKey, label, kinds]) => {
        const pickedRows = picked.map((d) => rows[d]);
        const was = shared(pickedRows, field);
        const now = field in files ? files[field] : was;
        const ok = pickedRows.find((r) => r && r[field] === now)?.[okKey];
        return html`<${LinkField} key=${field} label=${label} kinds=${kinds} title=${`Choose the ${label}`}
          hint=${now === "mixed" ? "the picked directions differ; choosing one sets it for all" : ""}
          value=${now === "mixed" ? null : fileLink(now, ok)}
          onChange=${(link) => setFiles((f) => ({ ...f, [field]: link ? link.ref : "" }))} />`;
      })}
      ${stages && html`<div class="cat-stages" role="group" aria-label="stages of the linked frame set">
        <div class="cat-stage-row">${STAGES.map((st) => html`<span key=${st.id}
          class=${"cat-stage" + (stages[st.id] ? " done" : next && next.id === st.id ? " next" : "")}>${st.label}</span>`)}</div>
        ${everyStage && form.status !== "approved" && html`<div class="cat-stage-note">
          <span>Every stage is done. Mark approved?</span>
          <button type="button" class="btn filled small" disabled=${picked.length === 0}
            onClick=${() => { set({ status: "approved" }); save("approved"); }}>mark approved</button></div>`}
        ${next && next.step && lead0 && onOpenSet && html`<div class="cat-stage-note">
          <span>Next: ${next.label}</span>
          <button type="button" class="btn tonal small"
            onClick=${() => onOpenSet({ project_path: lead0.source.project, set: lead0.source.ref }, next.step)}>open in ${next.step}</button></div>`}
      </div>`}
      <label class="knob cat-field"><span class="knob-label">notes</span>
        <textarea class="cat-notes" rows="3" aria-label="notes" value=${form.notes}
          onInput=${(e) => set({ notes: e.currentTarget.value })}></textarea></label>
      ${history.length > 0 && html`<div class="hint">history · ${history.slice(0, 4).map((h) => `${h.at.slice(5, 10)} ${statusMeta(h.from_status).label} to ${statusMeta(h.to_status).label}`).join(" · ")}</div>`}
  </${Drawer}>`;
}
