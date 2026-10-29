"use strict";

// The line-up: the cast side by side, so it can be judged together. Two views of it:
// - one animation (the height check): every character doing one anim type on one floor, each
//   standing by its lowest opaque pixel. A character with a set standing height has a dashed line
//   at that height over its sprite and a bracket from its measured top with the difference; a table
//   beside says how tall each stands, how tall it is set, its fps and frames, what is off, and sets
//   the standing height from the file.
// - every animation: one floor per anim type the cast requires or has, a column per character, all
//   at one zoom, so a short walk or a fast imp stands out down a column or across a row.
// "True scale" draws every file at one zoom (a file's pixel is a game pixel); "same height" makes
// them all as tall. A click on a sprite opens the player; on an empty cell, the slot.

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { t, tn } from "../../lib/i18n.js";
import { EmptySlot, EmptyState } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import { usePref } from "../../lib/prefs.js";
import { Segmented } from "../../ui/toggles.js";
import { ChipGroup } from "../../ui/chip.js";
import { PlayBar, Sprite, behindClass, fitZoom, standsOf, useAnims, usePlayback } from "../../shared/anim_play.js";
import { DIRECTIONS, MIRROR, useAssign } from "../../shared/assign_dialog.js";
import { ROLES, directionLabel } from "../../shared/catalog_status.js";
import { SlotPlayer, playsOf, slotOf } from "./slot_player.js";
import { PageHead } from "../../ui/page_head.js";
import * as api from "../../lib/api.js";

const FACINGS = ["right", "left", "down", "up"]; // named as the directions are everywhere (directionLabel)
const ORDERS = ["height", "name", "role"];
const VIEWS = ["one", "every"];
const FLOOR = 30; // px under the floor line, for the feet's shadow of room
const ROW_FLOOR = 14; // the same under each floor of "every animation"
const OFF = 0.1; // how far a measured height may be from the set one before it is said
const ROOM = 300; // px the tallest file may stand at "fit"
const ROW_ROOM = 110; // the same in a floor of "every animation"
const HEAD = 120; // px of a floor's head in "every animation"

// Which slot of a character shows for an anim type facing a way: that way, else the opposite one
// mirrored, else any way it has (as drawn). {slot, direction, mirrored} or null.
function pick(data, character, typeId, facing) {
  const names = DIRECTIONS[character.directions] || [""];
  const has = (d) => playsOf(slotOf(data, character, typeId, d));
  if (names.length === 1) return has(names[0]) ? { direction: names[0], mirrored: false, ref: has(names[0]) } : null;
  if (has(facing)) return { direction: facing, mirrored: false, ref: has(facing) };
  if (MIRROR[facing] && has(MIRROR[facing])) return { direction: MIRROR[facing], mirrored: true, ref: has(MIRROR[facing]) };
  const any = names.find(has);
  return any !== undefined ? { direction: any, mirrored: false, ref: has(any), asDrawn: true } : null;
}

// The middle pace: of an even count, halfway between the two middle ones, so of two characters at
// 8 and 12 neither is said to be off, rather than always the slower one.
const median = (values) => {
  const sorted = [...values].sort((a, b) => a - b);
  const half = Math.floor(sorted.length / 2);
  if (!sorted.length) return null;
  return sorted.length % 2 ? sorted[half] : (sorted[half - 1] + sorted[half]) / 2;
};

// Off by the line-up's two rules: a set standing height more than a tenth from the measured one,
// and an fps 2 or more from the middle one.
const heightOff = (stands, set) => !!(stands && set && Math.abs(stands - set) / set > OFF);
const fpsOff = (fps, middle) => !!(fps && middle && Math.abs(fps - middle) >= 2);
// A signed difference in px, with a real minus.
const signed = (n) => (n > 0 ? `+${n}` : n < 0 ? `−${-n}` : "0");

// The cast in the chosen order: tallest first (those with nothing measured last), by name, or by
// role in the catalog's order and then by name.
function ordered(cast, order, heightOf) {
  const byName = (a, b) => a.character.name.localeCompare(b.character.name);
  const role = (c) => { const i = ROLES.indexOf(c.character.role); return i < 0 ? ROLES.length : i; };
  return [...cast].sort((a, b) => {
    if (order === "height") return (heightOf(b) || 0) - (heightOf(a) || 0) || byName(a, b);
    if (order === "role") return role(a) - role(b) || byName(a, b);
    return byName(a, b);
  });
}

export function LineupTab({ data, matrix, act, open, onOpenSet }) {
  const playback = usePlayback("catalog.lineup");
  const playable = data.anim_types.filter((a) => data.animations.some((s) => s.anim_type_id === a.id && s.character_id && playsOf(s)));
  const [chosen, setChosen] = usePref("catalog.lineup.type", "", { scope: "global" });
  const typeId = playable.some((a) => a.id === chosen) ? chosen : (playable.find((a) => a.name === "walk") || playable[0] || {}).id;
  const [facing, setFacing] = usePref("catalog.lineup.facing", "right", { valid: (v) => FACINGS.includes(v), scope: "global" });
  const [size, setSize] = usePref("catalog.lineup.size", "true", { valid: (v) => v === "true" || v === "same", scope: "global" });
  const [order, setOrder] = usePref("catalog.lineup.order", "height", { valid: (v) => ORDERS.includes(v), scope: "global" });
  const [view, setView] = usePref("catalog.lineup.view", "one", { valid: (v) => VIEWS.includes(v), scope: "global" });
  const roles = [...new Set(data.characters.map((c) => c.role))];
  const [role, setRole] = useState("all");
  const { dialog, assign } = useAssign(act);
  const [playing, setPlaying] = useState(null); // {character, typeId, direction}

  const members = data.characters.filter((c) => role === "all" || c.role === role);
  const rowOf = (c) => matrix.rows.find((r) => r.character_id === c.id);
  // "every animation": the anim types the cast requires or has, in the matrix's order.
  const types = matrix.anim_types.filter((a) => members.some((c) => rowOf(c)?.cells[a.id]));
  const grid = view === "every"
    ? types.map((a) => ({ type: a, cells: members.map((c) => ({ character: c, cell: rowOf(c)?.cells[a.id], shows: pick(data, c, a.id, facing) })) }))
    : [];
  const one = view === "one"
    ? members.map((c) => ({ character: c, shows: typeId ? pick(data, c, typeId, facing) : null }))
    : [];
  const shown = view === "every" ? grid.flatMap((r) => r.cells) : one;
  const anims = useAnims([...new Set(shown.filter((c) => c.shows).map((c) => c.shows.ref))]);
  const animOf = (c) => (c.shows ? anims[c.shows.ref] : undefined);
  const zoom = fitZoom(playback.zoom, Math.max(0, ...shown.map(animOf).filter(Boolean).map((a) => a.height)), view === "every" ? ROW_ROOM : ROOM);
  const tallest = Math.max(1, ...shown.map((c) => standsOf(animOf(c)) || 0));
  // Same height: every one scaled to the tallest at this zoom.
  const scaleOf = (anim) => (size === "same" && standsOf(anim) ? (tallest * zoom) / standsOf(anim) : zoom);
  const play = (character, type, direction) => setPlaying({ character, typeId: type, direction });

  const tools = html`
    <${Segmented} label=${t("view")} value=${view} onChange=${setView}
      options=${[["one", t("one animation")], ["every", t("every animation")]]} />
    ${view === "one" && html`<${ChipGroup} label=${t("animation")} value=${typeId} onChange=${setChosen} className="cat-chips"
      options=${playable.map((a) => ({ value: a.id, label: a.name }))} />`}
    <${Segmented} label=${t("facing")} value=${facing} onChange=${setFacing}
      options=${FACINGS.map((d) => [d, d])} />
    <span class="hint">${t("order")}</span>
    <${Segmented} label=${t("order")} value=${order} onChange=${setOrder}
      options=${[["height", t("by height")], ["name", t("by name")], ["role", t("by role")]]} />`;
  const extra = html`
    <span class="hint">${t("size")}</span>
    <${Segmented} label=${t("size")} value=${size} onChange=${setSize} options=${[["true", t("true scale")], ["same", t("same height")]]} />
    ${roles.length > 1 && html`<${Segmented} label=${t("role")} value=${role} onChange=${setRole} options=${[["all", t("all")], ...roles.map((r) => [r, r])]} />`}`;

  const body = view === "every"
    ? html`<${EveryAnimation} grid=${grid} members=${ordered(members.map((c) => ({ character: c })), order, (c) => {
        const heights = grid.map((r) => standsOf(animOf(r.cells.find((x) => x.character.id === c.character.id))) || 0);
        return Math.max(0, ...heights) || c.character.standing_height;
      }).map((c) => c.character)}
        animOf=${animOf} zoom=${zoom} scaleOf=${scaleOf} playback=${playback} onPlay=${play} open=${open} tools=${tools} extra=${extra} />`
    : html`<${HeightCheck} data=${data} cast=${ordered(one, order, (c) => standsOf(animOf(c)))} typeId=${typeId} facing=${facing} size=${size}
        animOf=${animOf} zoom=${zoom} scaleOf=${scaleOf} tallest=${tallest} playback=${playback} onPlay=${play} act=${act}
        assign=${assign} tools=${tools} extra=${extra} />`;

  return html`<div class="cat-page cat-lineup">
    ${playable.length === 0
      ? html`<${PageHead} title=${t("line-up")} hint=${t("does every character stand as tall as it should, and move at the same pace")} />
        <${EmptyState} inline icon=${IconFilm} title=${t("no animation files yet")}>${t("Save one from animate, or assign one from the library or a character's reel.")}<//>`
      : body}
    ${dialog}
    ${playing && html`<${SlotPlayer} data=${data} character=${playing.character} typeId=${playing.typeId} direction=${playing.direction}
      act=${act} open=${open} onOpenSet=${onOpenSet} onClose=${() => setPlaying(null)} />`}
  </div>`;
}

// The head of either view: the title, what it asks, the tools, and how many are off at the right.
function Head({ hint, tools, off }) {
  return html`<${PageHead} title=${t("line-up")} hint=${hint}>
    ${tools}
    <span class="grow"></span>
    ${off ? html`<span class="lineup-off">${tn(off, "{n} off", "{n} off")}</span>` : html`<span class="hint">${t("nothing off")}</span>`}
  <//>`;
}

// One animation: the floor on the left, the table on the right.
function HeightCheck({ data, cast, typeId, facing, size, animOf, zoom, scaleOf, tallest, playback, onPlay, act, assign, tools, extra }) {
  const type = data.anim_types.find((a) => a.id === typeId);
  const fpsMiddle = median(cast.map(animOf).filter(Boolean).map((a) => a.fps));
  const setOf = (c) => c.character.standing_height || null;
  const lines = cast.map((c) => {
    const anim = animOf(c);
    const stands = standsOf(anim);
    return { ...c, anim, stands, set: setOf(c), tall: heightOff(stands, setOf(c)), quick: fpsOff(anim && anim.fps, fpsMiddle) };
  });
  const off = lines.filter((l) => l.tall || l.quick).length;

  const high = Math.max(160, ...lines.map((l) => {
    if (!l.anim || !l.anim.box) return 0;
    const z = scaleOf(l.anim);
    // The file's top over the floor, and the set height's line with room for it.
    return Math.max((l.anim.box.bottom + 1) * z, (l.set || 0) * z + 12);
  })) + 24;
  // Every column as wide as the widest sprite and its bracket, so the names line up under them.
  const wide = Math.max(130, ...lines.map((l) => (l.anim ? l.anim.width * scaleOf(l.anim) + 80 : 0)));
  const columns = { gridTemplateColumns: `repeat(${Math.max(1, lines.length)}, ${Math.ceil(wide)}px)` };
  const ruler = size === "true" ? Array.from({ length: Math.floor(tallest / 16) }, (_, i) => (i + 1) * 16) : [];

  const notes = (l) => {
    if (!l.shows) return [type ? t("no {type} yet", { type: type.name }) : t("no file yet")];
    const said = [];
    if (l.shows.mirrored) said.push(t("{side}, mirrored", { side: directionLabel(l.shows.direction) }));
    if (l.shows.asDrawn) said.push(t("only {side}", { side: directionLabel(l.shows.direction) }));
    return said;
  };
  const setFromFile = (l) =>
    act(api.catalog.characters.save({ id: l.character.id, standing_height: l.stands }),
      t("{name} stands {n} px now", { name: l.character.name, n: l.stands }));

  return html`
    <${Head} hint=${t("does every character stand as tall as it should, and move at the same pace")} tools=${tools} off=${off} />
    <${PlayBar} playback=${playback} zooms=${["fit", 1, 2, 3, 4]} extra=${extra} />
    <div class="lineup-check">
      <div class="anim-scroll lineup-floor"><div class="anim-lineup">
        <div class=${"anim-stage-floor " + behindClass(playback.behind)} style=${{ height: `${high + FLOOR}px` }}>
          ${ruler.map((k) => html`<span key=${k} class="anim-ruler" style=${{ bottom: `${FLOOR + k * zoom}px` }}><span class="mono">${k} px</span></span>`)}
          <span class="anim-floor" style=${{ bottom: `${FLOOR}px` }}></span>
          <div class="anim-cast" style=${columns}>
            ${lines.map((l) => {
              const label = `${l.character.name} ${type ? type.name : ""}`;
              if (!l.shows) {
                return html`<${EmptySlot} key=${l.character.id} className="anim-actor none" icon=${IconFilm}
                  style=${{ height: `${high + FLOOR}px` }}
                  action=${html`<button type="button" class="btn tonal small" onClick=${() => assign({ character: l.character, animTypeId: typeId,
                    directions: (DIRECTIONS[l.character.directions] || [""]).includes(facing) ? [facing] : null })}>${t("assign…")}</button>`}>${type
                    ? t("no {type} yet", { type: type.name }) : t("no file yet")}<//>`;
              }
              const z = scaleOf(l.anim);
              // Stand on the floor by the lowest opaque pixel: the clear rows under it go below the line.
              const under = l.anim && l.anim.box ? (l.anim.height - 1 - l.anim.box.bottom) * z : 0;
              const half = l.anim ? (l.anim.width * z) / 2 : 0;
              const gap = l.set && l.stands ? l.stands - l.set : 0;
              return html`<button type="button" key=${l.character.id} class="anim-actor" style=${{ height: `${high + FLOOR}px` }}
                aria-label=${label} title=${t("{what}: open the player", { what: label })}
                onClick=${() => onPlay(l.character, typeId, l.shows.direction)}>
                <span style=${{ marginBottom: `${FLOOR - under}px` }}>
                  <${Sprite} url=${l.shows.ref} anim=${l.anim} clock=${playback.clock} zoom=${z} mirror=${l.shows.mirrored} alt=${label} />
                </span>
                ${l.set && l.stands && html`
                  <span class=${"lineup-set" + (l.tall ? " off" : "")} style=${{ bottom: `${FLOOR + l.set * z}px` }}
                    title=${t("set to stand {n} px", { n: l.set })}></span>
                  ${gap !== 0 && html`
                    <span class=${"lineup-gap" + (l.tall ? " off" : "")}
                      style=${{ bottom: `${FLOOR + Math.min(l.stands, l.set) * z}px`, height: `${Math.abs(gap) * z}px`, left: `calc(50% + ${half + 8}px)` }}>
                      <span class="lineup-delta mono">${signed(gap)}</span>
                    </span>`}`}
              </button>`;
            })}
          </div>
        </div>
        <div class="anim-cast anim-names" style=${columns}>
          ${lines.map((l) => html`<div key=${l.character.id} class="anim-name"><b>${l.character.name}</b></div>`)}
        </div>
      </div></div>
      <div class="lineup-side">
        <table class="disk-table lineup-table" aria-label=${t("heights and pace")}>
          <thead><tr>
            <th>${t("character")}</th><th class="num">${t("stands")}</th><th class="num">${t("set")}</th>
            <th class="num">fps</th><th class="num">${t("frames")}</th><th aria-label=${t("set from file")}></th>
          </tr></thead>
          <tbody>
            ${lines.map((l) => html`<tr key=${l.character.id}>
              <th scope="row"><b>${l.character.name}</b>${notes(l).map((n) => html`<span key=${n} class="hint lineup-note">${n}</span>`)}</th>
              <td class="num">${l.stands ? `${l.stands} px` : "–"}</td>
              <td class=${"num" + (l.tall ? " off" : "")}>${l.set ? `${l.set} px` : html`<span class="hint">${t("not set")}</span>`}</td>
              <td class=${"num" + (l.quick ? " off" : "")}>${l.anim ? l.anim.fps : "–"}</td>
              <td class="num">${l.anim ? l.anim.frames.length : "–"}</td>
              <td>${l.stands && l.stands !== l.set && html`<button type="button" class="btn tonal small"
                aria-label=${t("set {name}'s standing height from the file", { name: l.character.name })}
                onClick=${() => setFromFile(l)}>${t("set from file")}</button>`}</td>
            </tr>`)}
          </tbody>
        </table>
        <p class="hint">${[
          fpsMiddle ? t("Middle pace is {fps} fps; one 2 or more away is marked.", { fps: fpsMiddle }) : "",
          t("Stands is the opaque height of the file in its pixels; set is the character's standing height, marked when more than a tenth away. Set from file writes the measured height as the character's."),
        ].filter(Boolean).join(" ")}</p>
        <p class="hint">${t("A character stands on the floor by its lowest opaque pixel. A click opens the player.")}</p>
      </div>
    </div>`;
}

// Every animation: a floor per anim type down, a character per column across.
function EveryAnimation({ grid, members, animOf, zoom, scaleOf, playback, onPlay, open, tools, extra }) {
  const columnOf = new Map(members.map((c, i) => [c.id, i]));
  const rows = grid.map((r) => {
    const cells = [...r.cells].sort((a, b) => columnOf.get(a.character.id) - columnOf.get(b.character.id));
    const middle = median(cells.map(animOf).filter(Boolean).map((a) => a.fps));
    return {
      ...r,
      cells: cells.map((c) => {
        const anim = animOf(c);
        const stands = standsOf(anim);
        // A standing height is how tall a character stands, so only a looping type (idle, walk, run) is
        // held to it: a jump's arc, a raised attack or a death is meant to be taller or shorter.
        const tall = r.type.loops ? heightOff(stands, c.character.standing_height) : false;
        return { ...c, anim, stands, off: tall || fpsOff(anim && anim.fps, middle) };
      }),
    };
  });
  const off = rows.reduce((n, r) => n + r.cells.filter((c) => c.off).length, 0);
  const wide = Math.max(110, ...rows.flatMap((r) => r.cells.map((c) => (c.anim ? c.anim.width * scaleOf(c.anim) + 20 : 0))));
  const columns = { gridTemplateColumns: `${HEAD}px repeat(${Math.max(1, members.length)}, minmax(${Math.ceil(wide)}px, 1fr))` };

  return html`
    <${Head} hint=${t("every animation, every character, one floor per animation")} tools=${tools} off=${off} />
    <${PlayBar} playback=${playback} zooms=${["fit", 1, 2, 3, 4]} extra=${extra} />
    ${rows.length === 0
      ? html`<p class="hint">${t("The cast requires no animation yet: give its characters a template.")}</p>`
      : html`<div class="anim-scroll"><div class="lineup-grid" role="table" aria-label=${t("every animation")}>
        <div class="lineup-grid-head" role="row" style=${columns}>
          <span role="columnheader"></span>
          ${members.map((c) => html`<div key=${c.id} role="columnheader" class="anim-name">
            <b>${c.name}</b>
            <span class="hint">${c.standing_height ? t("{role} · set {n} px", { role: c.role, n: c.standing_height }) : c.role}</span>
          </div>`)}
        </div>
        ${rows.map((r) => {
          const needed = r.cells.filter((c) => c.cell);
          const made = needed.filter((c) => c.shows).length;
          const high = Math.max(84, ...r.cells.map((c) => (c.anim && c.anim.box ? (c.anim.box.bottom + 1) * scaleOf(c.anim) : 0))) + 12;
          return html`<div key=${r.type.id} class=${"lineup-row " + behindClass(playback.behind)} role="row" aria-label=${r.type.name} style=${columns}>
            <span class="anim-floor" style=${{ bottom: `${ROW_FLOOR}px`, left: `${HEAD}px` }}></span>
            <div class="lineup-row-head" role="rowheader">
              <b>${r.type.name}</b>
              <span class=${"mono " + (made === 0 && needed.length ? "lineup-none" : "hint")}>${t("{k} of {n}", { k: made, n: needed.length })}</span>
            </div>
            ${r.cells.map((c) => {
              const label = `${c.character.name} ${r.type.name}`;
              if (!c.shows) {
                return html`<div key=${c.character.id} role="cell" class="lineup-cell" style=${{ height: `${high + ROW_FLOOR}px` }}>
                  <button type="button" class="lineup-ghost" aria-label=${t("{what}: open the slot", { what: label })}
                    onClick=${() => open({ kind: "cell", ownerId: c.character.id, typeId: r.type.id })}>
                    <${EmptySlot} icon=${null} className="lineup-ghost-slot">${c.cell && c.cell.required ? t("required") : t("not in template")}<//>
                  </button>
                </div>`;
              }
              const z = scaleOf(c.anim);
              const under = c.anim && c.anim.box ? (c.anim.height - 1 - c.anim.box.bottom) * z : 0;
              return html`<div key=${c.character.id} role="cell" class="lineup-cell" style=${{ height: `${high + ROW_FLOOR}px` }}>
                <button type="button" class="anim-actor" aria-label=${label} title=${t("{what}: open the player", { what: label })}
                  onClick=${() => onPlay(c.character, r.type.id, c.shows.direction)}>
                  <span style=${{ marginBottom: `${ROW_FLOOR - under}px` }}>
                    <${Sprite} url=${c.shows.ref} anim=${c.anim} clock=${playback.clock} zoom=${z} mirror=${c.shows.mirrored} alt=${label} />
                  </span>
                </button>
                ${c.anim && html`<span class=${"lineup-say mono" + (c.off ? " off" : "")}>${c.stands ? `${c.stands} px · ` : ""}${c.anim.fps}</span>`}
              </div>`;
            })}
          </div>`;
        })}
      </div></div>`}
    <p class="hint">${t("One floor per animation type in the cast's templates, at one zoom: a walk shorter than its own idle, or an imp that runs twice as fast as the rest, stands out down a column or across a row. A dashed cell is not made; a click opens the slot.")}</p>`;
}
