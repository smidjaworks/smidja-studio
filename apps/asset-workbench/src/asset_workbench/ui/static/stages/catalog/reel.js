"use strict";

// A character's reel (canvas C, all on one floor): a floor strip per direction it has, every one of
// its animations side by side on it at one zoom, a file's pixel a game pixel, each standing by its
// lowest opaque pixel, so a run that grew a head taller than the idle shows at once. A dashed line
// marks the set standing height; an animation more than a tenth off it says so. All play on one
// clock; paused, a step moves every sprite a frame. A direction with no file can show the opposite
// one mirrored (left for right); a required one not made is an empty slot to assign. A click opens
// the player; *open in scene* takes the animation to compose's scene step as its base.

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { t, tn } from "../../lib/i18n.js";
import { EmptySlot } from "../../ui/empty.js";
import { IconArrowRight, IconFilm, IconFolder, IconLayers, IconPlay } from "../../ui/icons.js";
import { ContextMenu } from "../../ui/menus.js";
import { Switch } from "../../ui/toggles.js";
import { PlayBar, Sprite, behindClass, fitZoom, standsOf, standsOff, useAnims, usePlayback } from "../../shared/anim_play.js";
import { DIRECTIONS, MIRROR, useAssign } from "../../shared/assign_dialog.js";
import { directionLabel } from "../../shared/catalog_status.js";
import { SlotPlayer, playsOf, sceneOf, slotOf } from "./slot_player.js";
import { useLibrary } from "./portrait.js";

const ROOM = 160; // px the tallest sprite may stand at "fit"
const FLOOR = 64; // px under the floor line: the name, the readout and *open in scene*
const EMPTY = 112; // px an empty slot stands at most
const NARROW = 124; // px a column is at the least (an empty slot and its button fit)

export function ReelView({ data, matrix, character, act, open, onOpenSet }) {
  const playback = usePlayback("catalog.reel");
  const [mirror, setMirror] = useState(true);
  const { dialog, assign } = useAssign(act);
  const { byId } = useLibrary();
  const [playing, setPlaying] = useState(null); // {typeId, direction}
  const [menu, setMenu] = useState(null); // {at, typeId, direction, slot, label}
  const row = matrix.rows.find((r) => r.character_id === character.id);
  const types = matrix.anim_types.filter((a) => row && row.cells[a.id]);
  const names = DIRECTIONS[character.directions] || [""];
  const standing = character.standing_height || null;

  // What each direction's strip shows of each anim type: its own file, the opposite one mirrored,
  // an empty slot (required, or a slot with no file), or nothing.
  const strips = names.map((d) => ({
    direction: d,
    shows: types.map((a) => {
      const slot = slotOf(data, character, a.id, d);
      const own = playsOf(slot);
      if (own) return { type: a, slot, url: own, from: d };
      const twinSlot = mirror && MIRROR[d] ? slotOf(data, character, a.id, MIRROR[d]) : null;
      const twin = playsOf(twinSlot);
      if (twin) return { type: a, slot: twinSlot, url: twin, from: MIRROR[d], mirrored: true };
      if (row.cells[a.id].required || slot) return { type: a, slot, empty: true, required: !!row.cells[a.id].required };
      return null;
    }).filter(Boolean),
  }));
  const urls = [...new Set(strips.flatMap((s) => s.shows.filter((x) => x.url).map((x) => x.url)))];
  const anims = useAnims(urls);
  const known = urls.map((u) => anims[u]).filter(Boolean);
  const zoom = fitZoom(playback.zoom, Math.max(standing || 0, ...known.map((a) => a.height)), ROOM);
  // Every strip as high as the tallest sprite (and the standing line), so the strips line up.
  const high = Math.max(EMPTY + 8, (standing || 0) * zoom + 22, ...known.map((a) => (a.box ? (a.box.bottom + 1) * zoom : a.height * zoom))) + 12;
  // An anim type's column is as wide in every strip, so a type stands above itself.
  const wide = Object.fromEntries(types.map((a) => [a.id, Math.max(NARROW, ...strips.flatMap((s) => s.shows
    .filter((x) => x.type.id === a.id && x.url && anims[x.url]).map((x) => anims[x.url].width * zoom + 16)))]));

  // What stands off its set height, once per anim type: "run stands 46 px". Only a looping type
  // (idle, walk, run) is held to it: a jump's arc, a raised attack or a death is meant to differ.
  const off = [];
  for (const a of types.filter((type) => type.loops)) {
    const shown = strips.flatMap((s) => s.shows).find((x) => x.type.id === a.id && x.url && standsOff(anims[x.url], standing));
    if (shown) off.push(t("{type} stands {n} px", { type: a.name, n: standsOf(anims[shown.url]) }));
  }

  const labelOf = (a, d) => `${character.name} ${a.name}${d ? " " + directionLabel(d) : ""}`;
  const toScene = (scene) => { if (scene.lineage) onOpenSet(scene.lineage, "compose"); };
  const menuItems = () => {
    const scene = sceneOf(menu.slot, byId);
    return [
      { id: "play", label: t("open the player"), icon: html`<${IconPlay} size="md" />` },
      ...(onOpenSet ? [{ id: "scene", label: t("open in scene →"), icon: html`<${IconLayers} size="md" />`, disabled: !scene.lineage, desc: scene.why || "" }] : []),
      "divider",
      { id: "slot", label: t("open the slot"), icon: html`<${IconArrowRight} size="md" />` },
      { id: "assign", label: t("assign another file…"), icon: html`<${IconFolder} size="md" />` },
    ];
  };
  const pickMenu = (id) => {
    if (id === "play") setPlaying({ typeId: menu.typeId, direction: menu.direction });
    else if (id === "scene") toScene(sceneOf(menu.slot, byId));
    else if (id === "slot") open({ kind: "cell", ownerId: character.id, typeId: menu.typeId });
    else if (id === "assign") assign({ character, animTypeId: menu.typeId, directions: [menu.direction] });
  };

  const sprite = (x, d) => {
    const anim = anims[x.url];
    const label = labelOf(x.type, d);
    // Stands on the floor by its lowest opaque pixel: the clear rows under it go below the line.
    const under = anim && anim.box ? (anim.height - 1 - anim.box.bottom) * zoom : 0;
    const warn = !x.mirrored && !!x.type.loops && standsOff(anim, standing);
    const scene = x.mirrored ? null : sceneOf(x.slot, byId);
    return html`<div key=${x.type.id} class=${"reel-col" + (x.mirrored ? " mirrored" : "")} style=${{ width: `${wide[x.type.id]}px` }}>
      <button type="button" class="reel-sprite" aria-label=${label} title=${t("{name}: open the player", { name: label })}
        style=${{ marginBottom: `${-under}px` }}
        onClick=${() => setPlaying({ typeId: x.type.id, direction: x.from })}
        onContextMenu=${(e) => { e.preventDefault(); setMenu({ at: { x: e.clientX, y: e.clientY }, typeId: x.type.id, direction: x.from, slot: x.slot, label }); }}>
        <${Sprite} url=${x.url} anim=${anim} clock=${playback.clock} zoom=${zoom} mirror=${!!x.mirrored} alt=${label} />
      </button>
      <div class="reel-say" style=${{ height: `${FLOOR}px` }}>
        <b>${x.type.name}</b>
        ${x.mirrored
          ? html`<span class="mono reel-read">${t("{side}, mirrored", { side: directionLabel(x.from) })}</span>`
          : html`<span class=${"mono reel-read" + (warn ? " warn" : "")}
              title=${warn ? t("set to stand {n} px", { n: standing }) : null}>${anim ? `${standsOf(anim) ? standsOf(anim) + " px · " : ""}${anim.fps} fps` : ""}</span>`}
        ${scene && onOpenSet && html`<button type="button" class="btn text small reel-scene" disabled=${!scene.lineage}
          title=${scene.lineage ? t("open its sheet's set in the scene step, with this animation as the base") : scene.why}
          onClick=${() => toScene(scene)}>${t("open in scene →")}</button>`}
      </div>
    </div>`;
  };

  const empty = (x, d) => html`<div key=${x.type.id} class="reel-col" style=${{ width: `${wide[x.type.id]}px` }}>
      <${EmptySlot} className="reel-empty" icon=${IconFilm} style=${{ height: `${Math.min(EMPTY, high - 12)}px` }}
        action=${html`<button type="button" class="btn tonal small"
          onClick=${() => assign({ character, animTypeId: x.type.id, directions: [d] })}>${t("assign animation…")}</button>`}>
        ${x.required ? t("not made") : t("nothing linked")}<//>
      <div class="reel-say" style=${{ height: `${FLOOR}px` }}>
        <b>${x.type.name}</b>
        <span class=${"mono reel-read" + (x.required ? " danger" : "")}>${x.required ? t("required") : t("no file")}</span>
      </div>
    </div>`;

  return html`<div class="cat-section cat-reel">
    <${PlayBar} playback=${playback} zooms=${["fit", 1, 2, 3, 4]}
      extra=${html`<${Switch} label=${t("mirror a missing side")} checked=${mirror} onChange=${() => setMirror(!mirror)} />
        <span class="grow"></span>
        ${off.length > 0 && html`<span class="reel-off">${tn(off.length, "{n} off: {list}", "{n} off: {list}", { list: off.join(", ") })}</span>`}`} />
    ${types.length === 0
      ? html`<p class="hint">${t("It requires no animation yet: give it a template under details.")}</p>`
      : html`<div class="anim-scroll"><div class="reel-floors">
          ${strips.map((s) => html`<div key=${"d" + s.direction} class="reel-strip" role="group"
              aria-label=${directionLabel(s.direction) || t("one direction")}>
            <span class="reel-side" style=${{ paddingBottom: `${FLOOR}px` }}>${directionLabel(s.direction) || t("one direction")}</span>
            <div class=${"reel-floor " + behindClass(playback.behind)} style=${{ height: `${high + FLOOR}px` }}>
              <span class="anim-floor" style=${{ bottom: `${FLOOR}px` }}></span>
              ${standing && html`<span class="reel-standing" style=${{ bottom: `${FLOOR + standing * zoom}px` }}>
                <span class="mono">${standing} px</span></span>`}
              ${s.shows.map((x) => (x.empty ? empty(x, s.direction) : sprite(x, s.direction)))}
            </div>
          </div>`)}
        </div></div>`}
    <p class="hint">${t("Every animation of the character on one floor at one zoom, standing by its lowest opaque pixel, on one clock. A click opens the player.")}</p>
    ${dialog}
    ${menu && html`<${ContextMenu} at=${menu.at} label=${menu.label} items=${menuItems()} onPick=${pickMenu} onClose=${() => setMenu(null)} />`}
    ${playing && html`<${SlotPlayer} data=${data} character=${character} typeId=${playing.typeId} direction=${playing.direction}
      act=${act} open=${open} onOpenSet=${onOpenSet} onClose=${() => setPlaying(null)} />`}
  </div>`;
}
