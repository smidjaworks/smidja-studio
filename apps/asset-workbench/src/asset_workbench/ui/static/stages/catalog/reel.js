"use strict";

// A character's reel: every animation it has, playing together on one clock, anim types across
// and directions down, so a character can be looked over at once and its animations never drift
// apart. Paused, a step moves every tile a frame. A direction with no file can show the opposite
// one mirrored (left for right), marked as such; or be given a file. A click opens the player.

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { EmptySlot } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import { Switch } from "../../ui/components.js";
import { PlayBar, Sprite, behindClass, fitZoom, useAnim, useAnims, usePlayback } from "../../shared/anim_play.js";
import { DIRECTIONS, MIRROR, useAssign } from "../../shared/assign_dialog.js";
import { StatusTag, directionLabel } from "../../shared/catalog_status.js";
import { SlotPlayer, playsOf, slotOf } from "./slot_player.js";

const ROOM = 200; // px a tile's sprite may stand at "fit"

function Tile({ url, mirrored, from, clock, zoom, behind, label, onOpen }) {
  const anim = useAnim(url);
  return html`<button type="button" class=${"anim-tile " + behindClass(behind) + (mirrored ? " mirrored" : "")} aria-label=${label} title=${label} onClick=${onOpen}>
    ${anim && html`<span class="anim-tile-say mono">${anim.frames.length} f · ${anim.fps} fps</span>`}
    ${mirrored && html`<span class="anim-tile-say end">${directionLabel(from)}, mirrored</span>`}
    <${Sprite} url=${url} anim=${anim} clock=${clock} zoom=${zoom} mirror=${mirrored} alt=${label} />
  </button>`;
}

export function ReelView({ data, matrix, character, act, open, onOpenSet }) {
  const playback = usePlayback("catalog.reel");
  const [mirror, setMirror] = useState(true);
  const { dialog, assign } = useAssign(act);
  const [playing, setPlaying] = useState(null); // {typeId, direction}
  const row = matrix.rows.find((r) => r.character_id === character.id);
  const columns = matrix.anim_types.filter((a) => row && row.cells[a.id]);
  const names = DIRECTIONS[character.directions] || [""];
  const urls = columns.flatMap((a) => names.map((d) => playsOf(slotOf(data, character, a.id, d)))).filter(Boolean);
  const anims = useAnims([...new Set(urls)]);
  const zoom = fitZoom(playback.zoom, Math.max(0, ...Object.values(anims).filter(Boolean).map((a) => a.height)), ROOM);

  return html`<div class="cat-section cat-reel">
    <${PlayBar} playback=${playback} zooms=${["fit", 1, 2, 3, 4]}
      extra=${html`<${Switch} label="mirror a missing side" checked=${mirror} onChange=${() => setMirror(!mirror)} />`} />
    ${columns.length === 0
      ? html`<p class="hint">It requires no animation yet: give it a template under details.</p>`
      : html`<div class="anim-reel" style=${{ gridTemplateColumns: `auto repeat(${columns.length}, minmax(120px, 1fr))` }}>
          <span></span>
          ${columns.map((a) => html`<span key=${a.id} class="anim-reel-head"><b>${a.name}</b><${StatusTag} status=${row.cells[a.id].status} /></span>`)}
          ${names.map((d) => html`
            <span key=${"l" + d} class="anim-reel-side hint">${directionLabel(d) || "one direction"}</span>
            ${columns.map((a) => {
              const own = playsOf(slotOf(data, character, a.id, d));
              const twin = mirror && !own && MIRROR[d] ? playsOf(slotOf(data, character, a.id, MIRROR[d])) : null;
              const label = `${character.name} ${a.name}${d ? " " + directionLabel(d) : ""}`;
              if (!own && !twin) {
                return html`<${EmptySlot} key=${a.id + d} className="anim-tile empty" icon=${IconFilm}
                  action=${html`<button type="button" class="btn tonal small"
                    onClick=${() => assign({ character, animTypeId: a.id, directions: [d] })}>assign animation…</button>`}>
                  ${row.cells[a.id].required ? "required, not made yet" : "nothing linked"}<//>`;
              }
              return html`<${Tile} key=${a.id + d} url=${own || twin} mirrored=${!own} from=${MIRROR[d]}
                clock=${playback.clock} zoom=${zoom} behind=${playback.behind} label=${label}
                onOpen=${() => setPlaying({ typeId: a.id, direction: own ? d : MIRROR[d] })} />`;
            })}`)}
        </div>`}
    <p class="hint">Every tile plays its animation file, or the animation its sheet names, at its own frame times, on one clock. A click opens the player.</p>
    ${dialog}
    ${playing && html`<${SlotPlayer} data=${data} character=${character} typeId=${playing.typeId} direction=${playing.direction}
      act=${act} open=${open} onOpenSet=${onOpenSet} onClose=${() => setPlaying(null)} />`}
  </div>`;
}
