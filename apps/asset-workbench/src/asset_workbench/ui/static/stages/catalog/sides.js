"use strict";

// A character's sides (canvas 2026-10-29, sides A): one animation, every direction the character
// faces, each placed where it faces and all on one clock, laid out as the game is seen (game ›
// about): one floor with left and right for a side view, a square seen from above for top-down, a
// diamond for isometric (with no view set, two directions read as a side view). A side with no file
// can show the opposite one mirrored and dimmed; a missing one is an empty slot to assign, and
// *make the missing sides…* opens the cell, whose drawer makes them from a side it has. Beside it, a
// line per side says what it shows. A click opens the player.

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { t, tn } from "../../lib/i18n.js";
import { EmptySlot } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import { Segmented, Switch } from "../../ui/toggles.js";
import { PlayBar, Sprite, behindClass, fitZoom, standsOf, useAnims, usePlayback } from "../../shared/anim_play.js";
import { DIRECTIONS, MIRROR, useAssign } from "../../shared/assign_dialog.js";
import { directionLabel } from "../../shared/catalog_status.js";
import { layoutOf } from "../../shared/game_view.js";
import { SlotPlayer, playsOf, slotOf } from "./slot_player.js";

const ROOM = 120; // px the tallest sprite may stand at "fit"
const SAY = 40; // px under a side's floor: its name and readout
const NARROW = 128; // px a side's cell is at the least (an empty slot and its button fit)

// Where each side stands, as [column, row] of the layout's grid: a square is 3 by 3 seen from above,
// up away from the camera; isometric is a diamond on a 5 by 5 grid, the diagonals along its edges.
const SQUARE = { up: [2, 1], up_right: [3, 1], right: [3, 2], down_right: [3, 3], down: [2, 3], down_left: [1, 3], left: [1, 2], up_left: [1, 1] };
const DIAMOND = { up: [3, 1], up_right: [4, 2], right: [5, 3], down_right: [4, 4], down: [3, 5], down_left: [2, 4], left: [1, 3], up_left: [2, 2] };
const CROSS = { up: [2, 1], right: [3, 2], down: [2, 3], left: [1, 2] };

export function SidesView({ data, matrix, character, act, open, onOpenSet }) {
  const playback = usePlayback("catalog.sides");
  const [mirror, setMirror] = useState(true);
  const { dialog, assign } = useAssign(act);
  const [playing, setPlaying] = useState(null); // {direction}
  const row = matrix.rows.find((r) => r.character_id === character.id);
  const types = matrix.anim_types.filter((a) => row && row.cells[a.id]);
  const [picked, setPicked] = useState(null);
  const type = types.find((a) => a.id === picked) || types.find((a) => a.loops) || types[0] || null;
  const names = DIRECTIONS[character.directions] || [""];
  const view = data.game ? data.game.view : null;
  const layout = layoutOf(view, names.length);

  // What each side shows of the animation: its own file, the opposite one mirrored, or an empty slot.
  const sides = type ? names.map((d) => {
    const slot = slotOf(data, character, type.id, d);
    const own = playsOf(slot);
    if (own) return { direction: d, slot, url: own, from: d };
    const twin = mirror && MIRROR[d] ? playsOf(slotOf(data, character, type.id, MIRROR[d])) : null;
    if (twin) return { direction: d, url: twin, from: MIRROR[d], mirrored: true };
    return { direction: d, slot, empty: true, required: !!row.cells[type.id].required };
  }) : [];
  const urls = [...new Set(sides.filter((s) => s.url).map((s) => s.url))];
  const anims = useAnims(urls);
  const known = urls.map((u) => anims[u]).filter(Boolean);
  const zoom = fitZoom(playback.zoom, Math.max(0, ...known.map((a) => a.height)), ROOM);
  // Every side as high and as wide as the largest, so the layout's grid is even.
  const high = Math.max(96, ...known.map((a) => (a.box ? (a.box.bottom + 1) * zoom : a.height * zoom))) + 8;
  const wide = Math.max(NARROW, ...known.map((a) => a.width * zoom + 16));
  const missing = sides.filter((s) => s.empty).length;
  const labelOf = (d) => `${character.name} ${type ? type.name : ""}${d ? " " + directionLabel(d) : ""}`;
  const sideName = (d) => directionLabel(d) || t("one direction");

  const cell = (s) => {
    const anim = s.url ? anims[s.url] : null;
    const under = anim && anim.box ? (anim.height - 1 - anim.box.bottom) * zoom : 0;
    const body = s.empty
      ? html`<${EmptySlot} className="sides-empty" icon=${IconFilm} style=${{ height: `${Math.min(96, high - 8)}px` }}
          action=${html`<button type="button" class="btn tonal small"
            onClick=${() => assign({ character, animTypeId: type.id, directions: [s.direction] })}>${t("assign animation…")}</button>`}>
          ${s.required ? t("not made") : t("nothing linked")}<//>`
      : html`<button type="button" class="sides-sprite" aria-label=${labelOf(s.direction)}
          title=${t("{name}: open the player", { name: labelOf(s.direction) })} style=${{ marginBottom: `${-under}px` }}
          onClick=${() => setPlaying({ direction: s.from })}>
          <${Sprite} url=${s.url} anim=${anim} clock=${playback.clock} zoom=${zoom} mirror=${!!s.mirrored} alt=${labelOf(s.direction)} />
        </button>`;
    return html`<div class=${"sides-cell" + (s.mirrored ? " mirrored" : "")} role="group" aria-label=${sideName(s.direction)}
        style=${{ width: `${wide}px`, ...place(s.direction) }}>
      <div class="sides-stand" style=${{ height: `${high}px` }}>${body}</div>
      <div class="sides-say" style=${{ height: `${SAY}px` }}>
        <b>${sideName(s.direction)}</b>
        <span class=${"mono sides-read" + (s.empty && s.required ? " danger" : "")}>${readout(s, anim)}</span>
      </div>
    </div>`;
  };

  function place(d) {
    if (layout === "floor") return {};
    const grid = names.length === 4 ? CROSS : layout === "diamond" ? DIAMOND : SQUARE;
    const at = grid[d];
    return at ? { gridColumn: String(at[0]), gridRow: String(at[1]) } : {};
  }

  function readout(s, anim) {
    if (s.empty) return s.required ? t("required") : t("no file");
    if (s.mirrored) return t("{side}, mirrored", { side: directionLabel(s.from) });
    return anim ? `${standsOf(anim) ? standsOf(anim) + " px · " : ""}${anim.fps} fps` : "";
  }

  const span = layout === "diamond" && names.length === 8 ? 5 : 3;
  const stage = layout === "floor"
    ? html`<div class=${"sides-floor " + behindClass(playback.behind)}>
        <span class="anim-floor" style=${{ bottom: `${SAY}px` }}></span>
        ${sides.map(cell)}
      </div>`
    : html`<div class=${"sides-compass " + layout + " " + behindClass(playback.behind)}
        style=${{ gridTemplateColumns: `repeat(${span}, ${wide}px)`, gridTemplateRows: `repeat(${span}, ${high + SAY}px)` }}>
        <span class="sides-ground" aria-hidden="true"></span>
        <span class="sides-centre" style=${{ gridColumn: String((span + 1) / 2), gridRow: String((span + 1) / 2) }}>
          <b>${type ? type.name : ""}</b><span class="hint">${view === "isometric" ? t("isometric") : t("seen from above")}</span>
        </span>
        ${sides.map(cell)}
      </div>`;

  return html`<div class="cat-section cat-sides">
    ${types.length > 1 && html`<${Segmented} label=${t("animation")} value=${type && type.id} onChange=${setPicked}
      options=${types.map((a) => [a.id, a.name])} />`}
    <${PlayBar} playback=${playback} zooms=${["fit", 1, 2, 3, 4]}
      extra=${html`<${Switch} label=${t("mirror a missing side")} checked=${mirror} onChange=${() => setMirror(!mirror)} />
        <span class="grow"></span>
        ${missing > 0 && html`<span class="sides-missing">${tn(missing, "{n} side missing", "{n} sides missing")}</span>
          <button type="button" class="btn tonal small" title=${t("open the slot, whose drawer makes the missing sides from one it has")}
            onClick=${() => open({ kind: "cell", ownerId: character.id, typeId: type.id })}>${t("make the missing sides…")}</button>`}`} />
    ${!type
      ? html`<p class="hint">${t("It requires no animation yet: give it a template under details.")}</p>`
      : html`<div class="sides-body">
          <div class="anim-scroll sides-stage">${stage}</div>
          <ul class="sides-list" aria-label=${t("every side")}>
            ${sides.map((s) => html`<li key=${"d" + s.direction}>
              <span class="sides-list-name">${sideName(s.direction)}</span>
              <span class=${"mono sides-read" + (s.empty && s.required ? " danger" : "")}>${s.empty ? (s.required ? t("missing") : t("no file"))
                : s.mirrored ? t("{side}, mirrored", { side: directionLabel(s.from) }) : t("made")}</span>
            </li>`)}
          </ul>
        </div>`}
    <p class="hint">${layout === "floor"
      ? t("A side view: the character faces left and right on one floor, on one clock. Set how the game is seen under game › about. A click opens the player.")
      : t("Every side the character faces, placed where it faces, on one clock. Set how the game is seen under game › about. A click opens the player.")}</p>
    ${dialog}
    ${playing && html`<${SlotPlayer} data=${data} character=${character} typeId=${type.id} direction=${playing.direction}
      act=${act} open=${open} onOpenSet=${onOpenSet} onClose=${() => setPlaying(null)} />`}
  </div>`;
}
