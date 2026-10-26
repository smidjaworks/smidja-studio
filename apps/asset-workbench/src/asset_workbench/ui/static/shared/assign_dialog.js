"use strict";

// "Assign to the catalog": a real sheet from the library, and which of its animations, becomes an
// anim type's, for a character (or an asset) and the directions picked. Opened from a library tile,
// from the sheet page next to its save, and from an empty card of a character's sheets. What is not
// given is chosen here: the sheet (the picker offers sheets only; a gif is a preview of one of their
// animations), then its animation, the owner, the anim type, the directions. An animation file
// handed in by its opener is still assigned on its own. A slot already pointing at another file, or
// at another animation of the sheet, is asked about, not replaced.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { SelectBox } from "../ui/components.js";
import { ChipGroup } from "../ui/chip.js";
import { useAction } from "../ui/action.js";
import { PickerBody } from "./picker.js";
import { Media } from "./media.js";
import { directionLabel, statusMeta } from "./catalog_status.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { folderName } from "../lib/format.js";
import { errorText } from "../lib/i18n.js";

// Frames per second of one pass of a sheet animation.
const fpsOf = (a) => (a.ms ? Math.max(1, Math.round((a.count * 1000) / a.ms)) : "?");

// The names a direction count means, in compass order (the server's vocab.DIRECTIONS).
export const DIRECTIONS = {
  1: [""],
  2: ["left", "right"],
  4: ["up", "right", "down", "left"],
  8: ["up", "up_right", "right", "down_right", "down", "down_left", "left", "up_left"],
};
// The direction a sprite faces when one facing the other way is drawn mirrored (up and down have none).
export const MIRROR = { left: "right", right: "left", up_left: "up_right", up_right: "up_left", down_left: "down_right", down_right: "down_left" };

const ownerKey = (owner) => (owner?.character_id ? "c:" + owner.character_id : owner?.asset_id ? "a:" + owner.asset_id : "");
const ownerOf = (key) => (key.startsWith("c:") ? { character_id: key.slice(2) } : key.startsWith("a:") ? { asset_id: key.slice(2) } : null);

// `entry` (a library entry) and `owner`, `animTypeId`, `directions` are what the opener already
// knows; `onDone(slots)` is called once the catalog has them.
// The assign dialog for a character's slots, for a catalog view: `assign({character, animTypeId,
// directions})` opens it, `dialog` is what to draw (null while closed), and a done assign goes
// through `act` so the catalog is read again.
export function useAssign(act) {
  const [asked, setAsked] = useState(null);
  const dialog = asked && html`<${AssignDialog} owner=${{ character_id: asked.character.id }} animTypeId=${asked.animTypeId}
    directions=${asked.directions} onClose=${() => setAsked(null)}
    onDone=${(slots) => { setAsked(null); act(Promise.resolve(slots), `assigned to ${asked.character.name}`); }} />`;
  return { dialog, assign: setAsked };
}

export function AssignDialog({ entry: given = null, owner: givenOwner = null, animTypeId = "", directions: givenDirections = null, onClose, onDone }) {
  const [catalog] = useAnswer(() => api.catalog.read(), [], { empty: { characters: [], assets: [], anim_types: [], animations: [] } });
  const [entry, setEntry] = useState(given);
  const [owner, setOwner] = useState(ownerKey(givenOwner));
  const [typeId, setTypeId] = useState(animTypeId);
  const [picked, setPicked] = useState(givenDirections);
  const [taken, setTaken] = useState("");
  const [chosen, setChosen] = useState("");
  const { busy, problem, run } = useAction({ inline: true });
  const isSheet = entry?.kind === "sheet";
  const [ofSheet] = useAnswer(() => (isSheet ? api.catalog.animations.ofSheet(entry.id) : Promise.resolve({ animations: [] })),
    [entry?.id], { empty: { animations: [] } });
  const named = ofSheet?.animations || [];
  // The animation picked, or the one called like the anim type, or the sheet's first.
  const typeName = (catalog?.anim_types || []).find((a) => a.id === typeId)?.name;
  const animation = isSheet ? (named.find((a) => a.name === chosen) || named.find((a) => a.name === typeName) || named[0] || null) : null;

  const who = ownerOf(owner);
  const character = who?.character_id && catalog?.characters.find((c) => c.id === who.character_id);
  const names = who?.asset_id ? [""] : DIRECTIONS[character?.directions || 1];
  const directions = (picked || names).filter((d) => names.includes(d));
  const slots = (catalog?.animations || []).filter((a) => a.anim_type_id === typeId
    && (who?.character_id ? a.character_id === who.character_id : a.asset_id === who?.asset_id));
  const statusOf = (typeOf) => {
    const own = (catalog?.animations || []).filter((a) => a.anim_type_id === typeOf
      && (who?.character_id ? a.character_id === who.character_id : a.asset_id === who?.asset_id));
    return own.length ? statusMeta(own[0].status).label : "missing";
  };
  // A sheet is assigned as the slot's sheet, an animation as its animation.
  const use = entry?.kind === "sheet" ? "sheet" : "animation";
  const field = use === "sheet" ? "sheet_ref" : "anim_ref";
  const already = slots.filter((s) => directions.includes(s.direction) && s[field]
    && (s[field] !== entry?.id || (animation && s.anim_name && s.anim_name !== animation.name)));
  // Who else is this sheet animation already.
  const usedBy = animation ? (catalog?.animations || []).filter((a) => a.sheet_ref === entry.id && a.anim_name === animation.name)
    .map((a) => {
      const by = catalog.characters.find((c) => c.id === a.character_id) || catalog.assets.find((x) => x.id === a.asset_id);
      const kind = catalog.anim_types.find((t) => t.id === a.anim_type_id);
      return `${by?.name || "?"} › ${kind?.name || "?"}${a.direction ? " " + directionLabel(a.direction) : ""}`;
    }) : [];

  const assign = (replace) => {
    setTaken("");
    return run(() => api.catalog.animations.assign({
      entry_id: entry.id, ...who, anim_type_id: typeId, directions, use, replace,
      ...(animation ? { animation: animation.name } : {}),
    }).catch((error) => {
      if (error.code === "catalog.slot_taken") { setTaken(errorText(error)); return null; }
      throw error;
    }), { onDone: (answer) => answer && onDone(answer.animations) });
  };

  const owners = catalog ? [
    ...catalog.characters.map((c) => ({ value: "c:" + c.id, label: c.name, detail: `${c.role} · ${c.directions === 1 ? "1 direction" : c.directions + " directions"}` })),
    ...catalog.assets.map((a) => ({ value: "a:" + a.id, label: a.name, detail: "asset" })),
  ] : [];
  const ready = entry && who && typeId && directions.length > 0;
  return html`<${Dialog} wide label="assign to the catalog" onClose=${onClose} locked=${busy}>
    <${DialogHeader} title="assign to the catalog" onClose=${onClose} disabled=${busy} />
    <div class="dialog-body assign-dialog">
      ${entry
        ? html`<div class="assign-file">
            <div class="assign-preview checker"><${Media} item=${entry} src=${api.library.imageUrl(entry.id)} className="px" /></div>
            <span class="hint">${entry.label || entry.id} · ${entry.kind}${isSheet
              ? ` · ${named.length === 1 ? "1 animation" : `${named.length} animations`}`
              : entry.count ? ` · ${entry.count} frames` : ""}</span>
            ${!given && html`<button type="button" class="btn text small" onClick=${() => setEntry(null)}>choose another</button>`}
          </div>`
        : html`<div class="assign-pick"><${PickerBody} inline places=${["library"]} keep=${(e) => e.kind === "sheet"}
            heading="the library's sheets" useLabel="use this" place="assign"
            onClick=${(img) => { setEntry(img); setChosen(""); }} onUse=${(img) => { setEntry(img); setChosen(""); }}
            empty=${{ library: "no sheets in the library yet; save one on the sheet page" }} /></div>`}
      <div class="assign-fields">
        ${isSheet && html`<div class="knob cat-field assign-anims"><span class="knob-label">animation on ${folderName(entry.file || "") || entry.label}</span>
          ${named.length
            ? html`<${ChipGroup} label="animation" value=${animation?.name} onChange=${setChosen} className="cat-chips"
                options=${named.map((a) => ({ value: a.name, label: `${a.name} · ${a.count} · ${fpsOf(a)} fps` }))} />`
            : html`<span class="hint">This sheet has no animations yet: make one on its sheet page, or assign the sheet alone.</span>`}
          ${usedBy.length > 0 && html`<span class="hint">${animation.name} is used by ${usedBy.join(", ")}.</span>`}
        </div>`}
        <div class="knob cat-field"><span class="knob-label">character or asset</span>
          <${SelectBox} label="character or asset" value=${owner} placeholder="choose…" options=${owners} searchable=${owners.length > 8}
            onChange=${(e) => { setOwner(e.currentTarget.value); setPicked(null); }} /></div>
        <div class="knob cat-field"><span class="knob-label">anim type</span>
          <${ChipGroup} label="anim type" value=${typeId} onChange=${setTypeId} className="cat-chips"
            options=${(catalog?.anim_types || []).map((a) => ({ value: a.id, label: who ? `${a.name} · ${statusOf(a.id)}` : a.name }))} /></div>
        ${names.length > 1 && html`<div class="knob cat-field"><span class="knob-label">directions</span>
          <${ChipGroup} label="directions" value=${directions} onChange=${setPicked} className="cat-chips"
            options=${names.map((d) => [d, directionLabel(d)])} /></div>`}
        ${(taken || already.length > 0) && html`<div class="assign-taken" role="status">
          <b>${taken || `${already.map((s) => directionLabel(s.direction) || "the slot").join(", ")} already ${already.length === 1 ? "points" : "point"} at another ${use}`}</b>
          <span class="hint">Replace it? The status stays as it is; frames, fps and size are read from this file where the slot has none.</span>
        </div>`}
        ${problem && html`<p class="note-error" role="alert">${problem}</p>`}
      </div>
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn text" onClick=${onClose} disabled=${busy}>cancel</button>
      <button type="button" class="btn filled" disabled=${busy || !ready} onClick=${() => assign(already.length > 0 || !!taken)}>
        ${already.length > 0 || taken ? "replace and assign" : animation ? `assign ${animation.name}` : "assign"}</button>
    </div>
  </${Dialog}>`;
}
