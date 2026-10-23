"use strict";

// The characters the game needs: a list, and a form for the one chosen. What a character requires
// is its template's animations, plus the ones added and minus the ones removed here; a template is
// live, so editing it in Setup changes every character that uses it. Template and requirement
// changes are written at once; the other fields are written by save.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { NumberField, Segmented, SelectBox, TextField } from "../../ui/components.js";
import { IconPlus, IconX } from "../../ui/icons.js";
import { TagEditor } from "../../shared/marks.js";
import { Avatar, Ring } from "../../shared/catalog_status.js";
import { LinkField } from "./link_field.js";
import { linkThumb, useLibrary } from "./portrait.js";
import { SheetsView } from "./sheets.js";
import { ScenesView } from "./scenes.js";
import { ReelView } from "./reel.js";
import * as api from "../../lib/api.js";
import { Chip } from "../../ui/chip.js";
import { Thumb } from "../../shared/thumb.js";
import { plural } from "../../lib/format.js";

const ROLES = ["player", "npc", "enemy", "boss", "other"];
const DIRECTIONS = [1, 2, 4, 8];
const NO_TEMPLATE = "";

function blank(variantOf) {
  return { id: null, name: "", description: "", role: "other", directions: 1, template_id: NO_TEMPLATE,
    variant_of: variantOf || "", standing_height: "", portrait: null, artist: "", license: "", notes: "", tags: [], extras: {} };
}

// How far a linked set may stand from the height before the chip turns amber: edit's default flag.
const DRIFT = 0.1;

// "sprite size": the height the character stands at in the game's pixels, and what its linked
// frame sets measure. The sets are read from the animations that link them, so the chip is a
// finding, not a field; "use median" sets the height from it. A variant that leaves the field
// blank stands as tall as its original (shown as the placeholder).
function SpriteSize({ draft, set, character, inherited }) {
  const [sizes, setSizes] = useState(null);
  const id = draft.id;
  useEffect(() => {
    if (!id) { setSizes(null); return undefined; }
    let current = true;
    api.catalog.characters.sizes(id).then((s) => current && setSizes(s)).catch(() => current && setSizes(null));
    return () => { current = false; };
  }, [id, character && character.updated]);
  const stands = Number(draft.standing_height) || inherited || 0;
  const sets = sizes ? sizes.sets : [];
  const drifts = stands > 0 && sets.some((s) => Math.abs(s.median - stands) > stands * DRIFT);
  const spread = sets.length ? (sizes.min === sizes.max ? `${sizes.min} px` : `${sizes.min}–${sizes.max} px`) : "";
  const title = sets.map((s) => `${s.name}: ${s.median} px (${s.frames} frames)`).join("\n");
  return html`<div class="cat-sprite-size">
    <${NumberField} label="standing height" unit="px tall" min="1" max="4096" value=${draft.standing_height}
      placeholder=${inherited ? String(inherited) : ""}
      title="how tall the character stands in the game's own pixels; pick, edit and normalise bring frames to it"
      onInput=${(e) => set({ standing_height: e.currentTarget.value })} />
    ${id && html`<span class=${"badge" + (drifts ? " warn" : sets.length ? " ok" : "")} title=${title || "no linked frame set has been measured yet"}>
      ${sets.length ? `${plural(sets.length, "set")} · ${spread}` : "no linked sets measured"}</span>`}
    ${id && html`<button type="button" class="btn tonal small" disabled=${!sets.length}
      title="set the standing height to the median of the linked sets"
      onClick=${() => set({ standing_height: String(sizes.median) })}>use median</button>`}
    ${!draft.standing_height && inherited ? html`<span class="hint">stands as tall as its original: ${inherited} px</span>` : null}
  </div>`;
}

function Requirements({ data, character, act }) {
  const types = new Map(data.anim_types.map((a) => [a.id, a]));
  const template = data.templates.find((t) => t.id === character.template_id);
  const base = new Set(template ? template.anim_type_ids : []);
  const extras = character.extras || {};
  const set = (typeId, mode) => act(api.catalog.setRequirement({ character_id: character.id, anim_type_id: typeId, mode }));
  const added = Object.keys(extras).filter((id) => extras[id] === "add" && !base.has(id));
  const addable = data.anim_types.filter((a) => !(base.has(a.id) && extras[a.id] !== "remove") && extras[a.id] !== "add");
  const chip = (typeId, text, cls, onClick, label) => html`<${Chip} key=${typeId + cls} className=${"cat-req " + cls}
    title=${label} label=${label} onClick=${onClick}>${text}${cls === "" || cls === "added" ? html` <${IconX} size=${11} />` : ""}<//>`;
  return html`<div class="cat-section">
    <div class="cat-row"><h3>Requires</h3>
      <${SelectBox} label="template" value=${character.template_id || NO_TEMPLATE} placeholder="no template"
        options=${[{ value: NO_TEMPLATE, label: "no template" }, ...data.templates.map((t) => ({ value: t.id, label: t.name, detail: `${t.anim_type_ids.length} animations` }))]}
        onChange=${(e) => act(api.catalog.applyTemplate({ character_id: character.id, template_id: e.currentTarget.value || null, clear_overrides: false }))} />
      <span class="hint">${template ? "a template is live: changing it in Setup changes every character that uses it" : "pick a template, or add animations one by one"}</span>
    </div>
    <div class="cat-chips">
      ${[...base].map((id) => types.get(id)).filter(Boolean).map((a) => extras[a.id] === "remove"
        ? chip(a.id, a.name + " (removed)", "removed", () => set(a.id, "default"), `bring back ${a.name}`)
        : chip(a.id, a.name, "", () => set(a.id, "remove"), `stop requiring ${a.name}`))}
      ${added.map((id) => types.get(id)).filter(Boolean).map((a) =>
        chip(a.id, a.name + " (added)", "added", () => set(a.id, "default"), `drop the added ${a.name}`))}
      ${addable.length > 0 && html`<${SelectBox} label="add an animation" placeholder="add an animation…" value=""
        options=${addable.map((a) => ({ value: a.id, label: a.name }))} onChange=${(e) => set(e.currentTarget.value, "add")} />`}
    </div>
    <p class="hint">A removed requirement keeps any work already done: that row stays in the matrix, marked extra.</p>
  </div>`;
}

// The pictures a character is drawn from. Made from the gallery's images; one can be dropped, or
// another library file or frame set linked. The ringed one is the portrait.
function References({ character, act }) {
  const { byId } = useLibrary();
  const refs = character.references || [];
  const same = (a, b) => a.kind === b.kind && a.ref === b.ref && (a.project || null) === (b.project || null);
  const write = (next, message) =>
    act(api.catalog.characters.save({ id: character.id, references: next.map(({ kind, ref, project }) => ({ kind, ref, project })) }), message);
  return html`<div class="cat-section">
    <div class="cat-row"><h3>References</h3>
      <span class="hint">${refs.length === 0 ? "none yet" : "the pictures it is drawn from, in order"}</span></div>
    <div class="cat-refs">
      ${refs.map((link) => html`<span key=${link.kind + link.ref + (link.project || "")}
        class=${"cat-ref" + (character.portrait && same(link, character.portrait) ? " portrait" : "") + (link.ok === false ? " broken" : "")}>
        ${linkThumb(link, byId, 160)
          ? html`<${Thumb} className="pic" src=${linkThumb(link, byId, 160)} lazy=${false} />` : html`<span class="hint">missing</span>`}
        <button type="button" class="icon-btn" aria-label="drop this reference" title="drop this reference"
          onClick=${() => write(refs.filter((other) => other !== link), "dropped a reference")}><${IconX} size=${11} /></button>
      </span>`)}
    </div>
    <${LinkField} label="add a reference" value=${null}
      onChange=${(link) => link && !refs.some((other) => same(other, link)) && write([...refs, link], "added a reference")} />
  </div>`;
}

// Set by the gallery's "make character", so the catalog opens on the character just made.
let wanted = null;
export const showCharacter = (id) => { wanted = id; };

// A character is seen four ways: its details (this form), its sheets, its scenes, and its reel
// (every animation playing).
function views(data, character, row) {
  const slots = data.animations.filter((a) => a.character_id === character.id && (a.sheet_ref || a.anim_ref)).length;
  const scenes = data.scenes.filter((s) => s.character_id === character.id).length;
  return [["details", "details"], ["sheets", html`sheets <span class="n">${slots}${row && row.total ? "/" + row.total : ""}</span>`],
    ["scenes", html`scenes <span class="n">${scenes}</span>`], ["reel", "▶ reel"]];
}

function CharacterForm({ data, matrix, start, act, open, onOpenSet, onSaved, onVariant, view, onView }) {
  const [draft, setDraft] = useState(start);
  const [confirming, setConfirming] = useState(false);
  const tagBox = useRef(null);
  const set = (change) => setDraft((d) => ({ ...d, ...change }));
  const fresh = !draft.id;
  const live = data.characters.find((c) => c.id === draft.id) || draft;
  const originals = data.characters.filter((c) => !c.variant_of && c.id !== draft.id);
  const body = () => ({
    ...(draft.id ? { id: draft.id } : {}), name: draft.name, description: draft.description, role: draft.role,
    directions: draft.directions, variant_of: draft.variant_of || null, portrait: draft.portrait, artist: draft.artist,
    standing_height: draft.standing_height === "" || draft.standing_height == null ? null : Number(draft.standing_height),
    license: draft.license, notes: draft.notes, tags: draft.tags,
    ...(fresh ? { template_id: draft.template_id || null } : {}),
  });
  const save = () =>
    act(api.catalog.characters.save(body()), fresh ? `added ${draft.name}` : `saved ${draft.name}`).then((saved) => saved && onSaved(saved.id));
  const remove = () => act(api.catalog.characters.remove(draft.id), `removed ${draft.name}`).then((ok) => ok && onSaved(null));

  const row = matrix.rows.find((r) => r.character_id === draft.id);
  const original = data.characters.find((c) => c.id === draft.variant_of);
  const inherited = original ? original.standing_height : null;
  return html`<div class="panel cat-form">
    <div class="cat-row head">
      <div class="grow"><h2>${fresh ? (draft.variant_of ? "New variant" : "New character") : draft.name || "Character"}</h2>
        ${!fresh && html`<div class="hint">${draft.role} · ${draft.directions === 1 ? "1 direction" : draft.directions + " directions"}${row && row.total ? ` · ${row.done} of ${row.total} approved` : ""}</div>`}</div>
      ${!fresh && html`<${Segmented} label="show" className="cat-views" value=${view} onChange=${onView} options=${views(data, live, row)} />`}
      ${!fresh && !draft.variant_of && html`<button type="button" class="btn tonal" onClick=${() => onVariant(draft.id)}>make a variant</button>`}
      ${!fresh && (confirming
        ? html`<button type="button" class="btn filled danger" onClick=${remove}>delete it and its animations</button>
               <button type="button" class="btn text" onClick=${() => setConfirming(false)}>keep</button>`
        : html`<button type="button" class="btn tonal" onClick=${() => setConfirming(true)}>delete</button>`)}
      <button type="button" class="btn filled" disabled=${!draft.name.trim()} onClick=${save}>${fresh ? "add" : "save"}</button>
    </div>
    ${!fresh && view === "sheets" ? html`<${SheetsView} data=${data} matrix=${matrix} character=${live} act=${act} />`
      : !fresh && view === "scenes" ? html`<${ScenesView} data=${data} character=${live} act=${act} />`
      : !fresh && view === "reel" ? html`<${ReelView} data=${data} matrix=${matrix} character=${live} act=${act} open=${open} onOpenSet=${onOpenSet} />`
      : details()}
  </div>`;

  function details() {
    return html`<div class="cat-details">
    <div class="cat-portrait-row">
      <${LinkField} portrait=${true} label="portrait" subject=${draft.name.trim()} value=${draft.portrait} onChange=${(portrait) => set({ portrait })} />
      <div class="cat-portrait-fields">
        <div class="cat-grid3 identity">
          <${TextField} label="name" value=${draft.name} placeholder="Fox Girl" onInput=${(e) => set({ name: e.currentTarget.value })} />
          <div class="knob cat-field"><span class="knob-label">role</span>
            <${SelectBox} label="role" value=${draft.role} options=${ROLES} onChange=${(e) => set({ role: e.currentTarget.value })} /></div>
          <div class="knob cat-field"><span class="knob-label">directions</span>
            <${Segmented} wide label="directions" value=${draft.directions} onChange=${(n) => set({ directions: n })}
              options=${DIRECTIONS.map((n) => [n, n])} /></div>
        </div>
        <${SpriteSize} draft=${draft} set=${set} character=${live} inherited=${inherited} />
        <label class="knob cat-field"><span class="knob-label">description</span>
          <textarea class="cat-notes" rows="2" aria-label="description" value=${draft.description}
            onInput=${(e) => set({ description: e.currentTarget.value })}></textarea></label>
        <div class="cat-grid3">
          <div class="knob cat-field"><span class="knob-label">variant of</span>
            <${SelectBox} label="variant of" value=${draft.variant_of || ""} placeholder="not a variant"
              options=${[{ value: "", label: "not a variant" }, ...originals.map((c) => ({ value: c.id, label: c.name }))]}
              onChange=${(e) => set({ variant_of: e.currentTarget.value })} /></div>
          <${TextField} label="artist" value=${draft.artist} onInput=${(e) => set({ artist: e.currentTarget.value })} />
          <${TextField} label="license" value=${draft.license} onInput=${(e) => set({ license: e.currentTarget.value })} />
        </div>
        <div class="knob cat-field">
          <${TagEditor} tags=${draft.tags} suggestions=${[]} inputRef=${tagBox}
            onAdd=${(tag) => set({ tags: [...new Set([...draft.tags, tag.toLowerCase()])] })}
            onRemove=${(tag) => set({ tags: draft.tags.filter((t) => t !== tag) })} /></div>
      </div>
    </div>
    <label class="knob cat-field"><span class="knob-label">notes</span>
      <textarea class="cat-notes" rows="2" aria-label="notes" value=${draft.notes}
        onInput=${(e) => set({ notes: e.currentTarget.value })}></textarea></label>
    ${fresh
      ? html`<div class="cat-section"><div class="cat-row"><h3>Requires</h3>
          <${SelectBox} label="template" value=${draft.template_id || NO_TEMPLATE} placeholder="no template"
            options=${[{ value: NO_TEMPLATE, label: "no template" }, ...data.templates.map((t) => ({ value: t.id, label: t.name, detail: `${t.anim_type_ids.length} animations` }))]}
            onChange=${(e) => set({ template_id: e.currentTarget.value })} />
          <span class="hint">${draft.variant_of ? "a variant starts with its original's template unless you pick one" : "you can change what it requires once it is added"}</span></div></div>`
      : html`<${Requirements} data=${data} character=${live} act=${act} />
        <${References} character=${live} act=${act} />`}
    </div>`;
  }
}

export function CharactersTab({ data, matrix, act, open, onOpenSet }) {
  const { byId } = useLibrary();
  const [chosen, setChosen] = useState(() => {
    const first = data.characters.some((c) => c.id === wanted) ? wanted : data.characters[0]?.id ?? "new";
    wanted = null;
    return first;
  });
  const [variantOf, setVariantOf] = useState("");
  const [view, setView] = useState("details");
  const selected = data.characters.find((c) => c.id === chosen);
  const start = selected
    ? { ...selected, template_id: selected.template_id || NO_TEMPLATE, variant_of: selected.variant_of || "",
        standing_height: selected.standing_height == null ? "" : String(selected.standing_height) }
    : blank(variantOf);
  const order = [];
  for (const c of data.characters.filter((c) => !c.variant_of)) {
    order.push(c, ...data.characters.filter((v) => v.variant_of === c.id));
  }
  for (const c of data.characters) if (!order.includes(c)) order.push(c);

  return html`<div class="cat-page cat-split">
    <div class="cat-list">
      <div class="cat-row"><h2>Characters</h2><span class="grow"></span>
        <button type="button" class="btn tonal" onClick=${() => { setVariantOf(""); setChosen("new"); }}><${IconPlus} size=${14} /> character</button></div>
      ${order.length === 0 ? html`<p class="hint">No characters yet. Fill in the form and add the first.</p>` : html`<div class="panel">
        ${order.map((c) => html`<button type="button" key=${c.id} class=${"cat-item" + (c.id === chosen ? " on" : "") + (c.variant_of ? " variant" : "")}
          aria-pressed=${c.id === chosen} onClick=${() => { setVariantOf(""); setChosen(c.id); }}>
          <${Avatar} name=${c.name} src=${linkThumb(c.portrait, byId, 96)} starred=${!!(c.portrait && c.portrait.kind === "library" && byId.get(c.portrait.ref)?.starred)} />
          <span class="grow"><b>${c.name}</b><span class="hint">${c.variant_of ? "variant" : c.role} · ${c.directions === 1 ? "1 direction" : c.directions + " directions"}${c.template_id ? " · " + (data.templates.find((t) => t.id === c.template_id)?.name || "") : ""}</span></span>
          <${Ring} percent=${matrix.rows.find((r) => r.character_id === c.id)?.percent ?? 0} />
        </button>`)}</div>`}
    </div>
    <${CharacterForm} key=${chosen + variantOf + (selected ? selected.updated : "")} data=${data} matrix=${matrix} start=${start} act=${act}
      open=${open} onOpenSet=${onOpenSet}
      view=${view} onView=${setView}
      onSaved=${(id) => { setVariantOf(""); setChosen(id || data.characters.find((c) => c.id !== chosen)?.id || "new"); }}
      onVariant=${(id) => { setVariantOf(id); setChosen("new"); }} />
  </div>`;
}
