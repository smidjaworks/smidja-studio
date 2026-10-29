"use strict";

// The player (shared/anim_player.js) on a character's slot: the animation file the slot points at, or
// the animation it names on its sheet,
// with its status, the files it names and where it was made from, the character's other animations
// and directions to go to, and the ways on (animate, the scene step, another file, the slot's drawer). Opened from
// a tile of the reel and a sprite of the line-up.

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { Segmented } from "../../ui/toggles.js";
import { ChipGroup } from "../../ui/chip.js";
import { AnimPlayer } from "../../shared/anim_player.js";
import { sheetAnimUrl } from "../../shared/anim_play.js";
import { DIRECTIONS, useAssign } from "../../shared/assign_dialog.js";
import { StatusTag, directionLabel } from "../../shared/catalog_status.js";
import { useLibrary } from "./portrait.js";
import * as api from "../../lib/api.js";
import { folderName } from "../../lib/format.js";
import { t } from "../../lib/i18n.js";

const fileName = (entry) => (entry ? folderName(entry.file) : "");

// What a slot plays, as a url: its own animation file when it has one that is still there, else the
// animation it names on its sheet (`draw`, from the server), else null.
export function playsOf(slot) {
  if (!slot) return null;
  if (slot.anim_ref && slot.anim_ok !== false) return api.library.imageUrl(slot.anim_ref);
  return slot.draw ? sheetAnimUrl(slot.draw) : null;
}

// Where a slot's animation opens in compose's scene step: its sheet's set (the set the library sheet
// was saved from, else the frame set the slot was made from), with the sheet animation it names as
// the base. {lineage} for onOpenSet(lineage, "compose"), or {why} it cannot: a slot that is only an
// animation file has no sheet animation for a scene to ride.
export function sceneOf(slot, byId) {
  if (!slot || !slot.sheet_ref || slot.sheet_ok === false) {
    return { why: t("only an animation file: a scene rides an animation of a sheet") };
  }
  const entry = byId ? byId.get(slot.sheet_ref) : null;
  const made = entry ? entry.provenance : null;
  const source = slot.source && slot.source.kind === "frameset" && slot.source.ok !== false ? slot.source : null;
  const lineage = made && made.project_path && made.set ? { project_path: made.project_path, set: made.set }
    : source ? { project_path: source.project, set: source.ref } : null;
  if (!lineage) return { why: t("the frame set its sheet was made from is not known") };
  return { lineage: { ...lineage, base: slot.anim_name || null } };
}

export function slotOf(data, character, typeId, direction) {
  return data.animations.find((a) => a.character_id === character.id && a.anim_type_id === typeId && a.direction === direction);
}

export function SlotPlayer({ data, character, typeId: startType, direction: startDirection, act, open, onOpenSet, onClose }) {
  const { byId } = useLibrary();
  const [typeId, setTypeId] = useState(startType);
  const [direction, setDirection] = useState(startDirection);
  const { dialog, assign } = useAssign(act);
  const slot = slotOf(data, character, typeId, direction);
  const url = playsOf(slot);
  const ref = slot && slot.anim_ref && slot.anim_ok !== false ? slot.anim_ref : null;
  const type = data.anim_types.find((a) => a.id === typeId);
  const names = DIRECTIONS[character.directions] || [""];
  const playable = (t, d) => !!playsOf(slotOf(data, character, t, d));
  const types = data.anim_types.filter((a) => names.some((d) => playable(a.id, d)));

  if (dialog) return dialog;
  const title = [character.name, type ? type.name : "", directionLabel(direction)].filter(Boolean).join(" · ");
  const source = slot && slot.source && slot.source.kind === "frameset" ? slot.source : null;
  const facts = [
    ["animation", ref ? html`<span class="mono">${fileName(byId.get(ref)) || ref}</span>`
      : url ? html`<span class="mono">${slot.anim_name || "all frames"}</span> on the sheet` : "none"],
    ...(slot && slot.sheet_ref ? [["sheet", html`<span class="mono">${fileName(byId.get(slot.sheet_ref)) || slot.sheet_ref}</span>`]] : []),
    ...(slot && slot.fps ? [["the slot says", `${slot.frames ? slot.frames + " frames at " : ""}${slot.fps} fps`]] : []),
    ...(source ? [["made from", `${source.ref}${source.ok === false ? " (gone)" : ""}`]] : []),
  ];
  const head = html`
    <${ChipGroup} label="animation" value=${typeId} className="cat-chips"
      onChange=${(id) => { setTypeId(id); if (!playable(id, direction)) setDirection(names.find((d) => playable(id, d)) ?? direction); }}
      options=${types.map((a) => ({ value: a.id, label: a.name }))} />
    ${names.length > 1 && html`<${Segmented} label="direction" value=${direction} onChange=${setDirection}
      options=${names.map((d) => ({ value: d, label: directionLabel(d), disabled: !playable(typeId, d) }))} />`}`;
  const scene = sceneOf(slot, byId);
  const actions = html`
    <button type="button" class="btn tonal" onClick=${() => { onClose(); open({ kind: "cell", ownerId: character.id, typeId }); }}>${t("open the slot")}</button>
    <button type="button" class="btn tonal" onClick=${() => assign({ character, animTypeId: typeId, directions: [direction] })}>${t("assign another file…")}</button>
    <span class="grow"></span>
    ${onOpenSet && html`<button type="button" class="btn tonal" disabled=${!scene.lineage}
      title=${scene.lineage ? t("open its sheet's set in the scene step, with this animation as the base") : scene.why}
      onClick=${() => { onClose(); onOpenSet(scene.lineage, "compose"); }}>${t("open in scene →")}</button>`}
    ${source && onOpenSet && source.ok !== false && html`<button type="button" class="btn filled"
      onClick=${() => { onClose(); onOpenSet({ project_path: source.project, set: source.ref }, "animate"); }}>${t("open its animations")}</button>`}`;
  return html`<${AnimPlayer} key=${url} url=${url} title=${title}
    status=${slot ? html`<${StatusTag} status=${slot.status} />` : null} facts=${facts} head=${head} actions=${actions} onClose=${onClose} />`;
}
