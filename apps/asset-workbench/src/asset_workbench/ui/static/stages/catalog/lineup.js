"use strict";

// The line-up: one animation, every character doing it side by side on one floor, so the cast
// can be judged together: is the imp as small as it should be, does the boss walk at the same
// pace? "True scale" draws every file at one zoom (a file's pixel is a game pixel) with a ruler;
// "same height" makes them all as tall. Each stands on the floor by its lowest opaque pixel, not
// the bottom of its file. Under each: its status, how tall it stands, its fps, and what is off.

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { usePref } from "../../lib/prefs.js";
import { Segmented } from "../../ui/components.js";
import { ChipGroup } from "../../ui/chip.js";
import { PlayBar, Sprite, behindClass, fitZoom, standsOf, useAnims, usePlayback } from "../../shared/anim_play.js";
import { AssignDialog, DIRECTIONS } from "../../shared/assign_dialog.js";
import { StatusTag, directionLabel } from "../../shared/catalog_status.js";
import { SlotPlayer, playsOf, slotOf } from "./slot_player.js";
import * as api from "../../lib/api.js";

const MIRROR = { left: "right", right: "left" };
const FACING = [["right", "right"], ["left", "left"], ["down", "down"], ["up", "up"]];
const FLOOR = 30; // px under the floor line, for the feet's shadow of room
const OFF = 0.1;
const ROOM = 300; // px the tallest file may stand at "fit" // how far a measured height may be from the set one before it is said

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

const median = (values) => {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted.length ? sorted[Math.floor(sorted.length / 2)] : null;
};

export function LineupTab({ data, act, open, onOpenSet }) {
  const playback = usePlayback("catalog.lineup");
  const playable = data.anim_types.filter((a) => data.animations.some((s) => s.anim_type_id === a.id && s.character_id && playsOf(s)));
  const [chosen, setChosen] = usePref("catalog.lineup.type", "", { scope: "global" });
  const typeId = playable.some((a) => a.id === chosen) ? chosen : (playable.find((a) => a.name === "walk") || playable[0] || {}).id;
  const [facing, setFacing] = usePref("catalog.lineup.facing", "right", { valid: (v) => FACING.some(([id]) => id === v), scope: "global" });
  const [size, setSize] = usePref("catalog.lineup.size", "true", { valid: (v) => v === "true" || v === "same", scope: "global" });
  const roles = [...new Set(data.characters.map((c) => c.role))];
  const [role, setRole] = useState("all");
  const [assigning, setAssigning] = useState(null); // a character
  const [playing, setPlaying] = useState(null); // {character, direction}

  const cast = data.characters.filter((c) => role === "all" || c.role === role)
    .map((c) => ({ character: c, shows: typeId ? pick(data, c, typeId, facing) : null }));
  const urls = cast.filter((c) => c.shows).map((c) => api.library.imageUrl(c.shows.ref));
  const anims = useAnims(urls);
  const animOf = (c) => (c.shows ? anims[api.library.imageUrl(c.shows.ref)] : undefined);
  const zoom = fitZoom(playback.zoom, Math.max(0, ...cast.map((c) => animOf(c)).filter(Boolean).map((a) => a.height)), ROOM);
  const tallest = Math.max(1, ...cast.map((c) => standsOf(animOf(c)) || 0));
  // Same height: every one scaled to the tallest at this zoom.
  const scaleOf = (anim) => (size === "same" && standsOf(anim) ? (tallest * zoom) / standsOf(anim) : zoom);
  const high = Math.max(160, ...cast.map((c) => {
    const anim = animOf(c);
    return anim && anim.box ? (anim.box.bottom + 1) * scaleOf(anim) : 0;
  })) + 24;
  // Every column as wide as the widest sprite, so the names line up under them.
  const wide = Math.max(150, ...cast.map((c) => { const anim = animOf(c); return anim ? anim.width * scaleOf(anim) + 20 : 0; }));
  const columns = { gridTemplateColumns: `repeat(${Math.max(1, cast.length)}, ${Math.ceil(wide)}px)` };
  const fpsMiddle = median(cast.map((c) => animOf(c)).filter(Boolean).map((a) => a.fps));
  const ruler = size === "true" ? Array.from({ length: Math.floor(tallest / 16) }, (_, i) => (i + 1) * 16) : [];
  const type = data.anim_types.find((a) => a.id === typeId);

  const notes = (c, anim) => {
    const said = [];
    if (c.shows.mirrored) said.push({ text: `${directionLabel(c.shows.direction)}, mirrored` });
    if (c.shows.asDrawn) said.push({ text: `only ${directionLabel(c.shows.direction)}` });
    if (anim && fpsMiddle && Math.abs(anim.fps - fpsMiddle) >= 2) said.push({ warn: true, text: `${anim.fps > fpsMiddle ? "faster" : "slower"} than most (${fpsMiddle} fps)` });
    const stands = standsOf(anim);
    if (stands && c.character.standing_height && Math.abs(stands - c.character.standing_height) / c.character.standing_height > OFF) {
      said.push({ warn: true, text: `set to stand ${c.character.standing_height} px` });
    }
    if (!c.character.standing_height) said.push({ text: "no standing height set" });
    return said;
  };

  return html`<div class="cat-page cat-lineup">
    <div class="cat-row head"><h2>Line-up</h2>
      <span class="hint grow">one animation, every character, side by side on one floor</span></div>
    ${playable.length === 0
      ? html`<p class="hint">No character has an animation file yet. Save one from animate, or assign one from the library or a character's reel.</p>`
      : html`
        <div class="anim-bar">
          <${ChipGroup} label="animation" value=${typeId} onChange=${setChosen} className="cat-chips"
            options=${playable.map((a) => ({ value: a.id, label: a.name }))} />
          <${Segmented} label="facing" value=${facing} onChange=${setFacing} options=${FACING} />
          <span class="hint">size</span>
          <${Segmented} label="size" value=${size} onChange=${setSize} options=${[["true", "true scale"], ["same", "same height"]]} />
          ${roles.length > 1 && html`<${Segmented} label="role" value=${role} onChange=${setRole} options=${[["all", "all"], ...roles.map((r) => [r, r])]} />`}
        </div>
        <${PlayBar} playback=${playback} zooms=${["fit", 1, 2, 3, 4]} />
        <div class="anim-scroll"><div class="anim-lineup">
        <div class=${"anim-stage-floor " + behindClass(playback.behind)} style=${{ height: `${high + FLOOR}px` }}>
          ${ruler.map((k) => html`<span key=${k} class="anim-ruler" style=${{ bottom: `${FLOOR + k * zoom}px` }}><span class="mono">${k} px</span></span>`)}
          <span class="anim-floor" style=${{ bottom: `${FLOOR}px` }}></span>
          <div class="anim-cast" style=${columns}>
            ${cast.map((c) => {
              const anim = animOf(c);
              const z = scaleOf(anim);
              const label = `${c.character.name} ${type ? type.name : ""}`;
              if (!c.shows) {
                return html`<div key=${c.character.id} class="anim-actor none" style=${{ height: `${high + FLOOR}px` }}>
                  <span class="hint">no ${type ? type.name : "file"} yet</span>
                  <button type="button" class="btn tonal small" onClick=${() => setAssigning(c.character)}>assign…</button>
                </div>`;
              }
              // Stand on the floor by the lowest opaque pixel: the clear rows under it go below the line.
              const under = anim && anim.box ? (anim.height - 1 - anim.box.bottom) * z : 0;
              return html`<button type="button" key=${c.character.id} class="anim-actor" style=${{ height: `${high + FLOOR}px` }}
                aria-label=${label} title=${`${label}: open the player`}
                onClick=${() => setPlaying({ character: c.character, direction: c.shows.direction })}>
                <span style=${{ marginBottom: `${FLOOR - under}px` }}>
                  <${Sprite} url=${api.library.imageUrl(c.shows.ref)} anim=${anim} clock=${playback.clock} zoom=${z} mirror=${c.shows.mirrored} alt=${label} />
                </span>
              </button>`;
            })}
          </div>
        </div>
        <div class="anim-cast anim-names" style=${columns}>
          ${cast.map((c) => {
            const anim = animOf(c);
            const slot = c.shows ? slotOf(data, c.character, typeId, c.shows.direction) : null;
            return html`<div key=${c.character.id} class="anim-name">
              <b>${c.character.name}</b>
              ${slot ? html`<${StatusTag} status=${slot.status} />` : html`<${StatusTag} status="missing" />`}
              ${anim && html`<span class="mono hint">${standsOf(anim) ? standsOf(anim) + " px · " : ""}${anim.fps} fps · ${anim.frames.length} f</span>`}
              ${c.shows && notes(c, anim).map((n) => html`<span key=${n.text} class=${"badge" + (n.warn ? " warn" : "")}>${n.text}</span>`)}
            </div>`;
          })}
        </div>
        </div></div>
        <p class="hint">A character stands on the floor by its lowest opaque pixel. Heights are the opaque part of the file, in its pixels; a set standing height that differs by more than a tenth is said. A click opens the player.</p>`}
    ${assigning && html`<${AssignDialog} owner=${{ character_id: assigning.id }} animTypeId=${typeId}
      directions=${(DIRECTIONS[assigning.directions] || [""]).includes(facing) ? [facing] : null}
      onClose=${() => setAssigning(null)}
      onDone=${() => { const who = assigning.name; setAssigning(null); act(Promise.resolve(), `assigned to ${who}`); }} />`}
    ${playing && html`<${SlotPlayer} data=${data} character=${playing.character} typeId=${typeId} direction=${playing.direction}
      act=${act} open=${open} onOpenSet=${onOpenSet} onClose=${() => setPlaying(null)} />`}
  </div>`;
}
