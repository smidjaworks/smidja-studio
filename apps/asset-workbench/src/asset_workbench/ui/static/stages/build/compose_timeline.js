"use strict";

// Compose's timeline: one column per composed position, and a row each for the base's frame,
// how long it plays (held ones marked), the selected layer's frame, where it was moved, and
// whether it is in front or behind.

import { useEffect, useRef } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import * as api from "./api.js";
import { label, nameOf, offsetOf } from "./compose_model.js";

// `ms(p)` is how long position p plays, `held(p)` whether that is a hold of the scene's own.
export function Timeline({ layout, base, layer, position, ms, held, onSeek, onOrder, v }) {
  const grid = useRef(null);
  useEffect(() => {
    const now = grid.current && grid.current.querySelector(".tl-base.now");
    if (now) now.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [position]);

  const rows = layer ? layout.layers[layer.id] || [] : [];
  const positions = Array.from({ length: layout.length }, (_, p) => p);
  const columns = `repeat(${layout.length}, minmax(64px, 1fr))`;

  return html`<div class="tl" ref=${grid} role="group" aria-label="timeline">
    <div class="tl-row" style=${`grid-template-columns: ${columns}`}>
      ${positions.map((p) => html`<button key=${p} type="button"
        class=${"tl-base tile" + (p === position ? " now" : "")}
        title=${`position ${p + 1} · frame ${layout.base[p] + 1}`} onClick=${() => onSeek(p)}>
        <img loading="lazy" draggable="false" alt=${"frame " + (layout.base[p] + 1)}
             src=${api.compose.baseThumbUrl(layout.base[p], 96, v)} />
        <span class="tl-num">${layout.base[p] + 1}</span>
      </button>`)}
    </div>
    <div class="tl-row tl-ms" style=${`grid-template-columns: ${columns}`}>
      ${positions.map((p) => html`<button key=${p} type="button" class=${"tl-hold" + (held(p) ? " on" : "")}
        title=${held(p) ? `held: plays ${ms(p)} ms (h doubles it again, shift+h lets it go)` : `plays ${ms(p)} ms (h holds it twice as long)`}
        onClick=${() => onSeek(p)}>${ms(p)} ms</button>`)}
    </div>
    ${layer && html`
      <div class="tl-row" style=${`grid-template-columns: ${columns}`}>
        ${positions.map((p) => {
          const row = rows[p];
          return html`<button key=${p} type="button"
            class=${"tl-layer tile" + (p === position ? " now" : "") + (row ? "" : " none")}
            title=${row ? `${nameOf(layer)} frame ${row.child}` : `${nameOf(layer)} is hidden here`}
            onClick=${() => onSeek(p)}>
            ${row && row.shadow
              ? html`<span class="cl-shadow" aria-hidden="true"></span><span class="tl-num">${Math.round(row.size[0])} px</span>`
              : row
              ? html`<img loading="lazy" draggable="false" alt="" src=${api.compose.layerUrl(layer.set, row.file, v)} />
                  <span class="tl-num">s${row.child}</span>`
              : html`<span class="tl-num">hidden</span>`}
          </button>`;
        })}
      </div>
      <div class="tl-row tl-keys" style=${`grid-template-columns: ${columns}`}>
        ${positions.map((p) => {
          const row = rows[p];
          const here = row && row.keyed;
          return html`<button key=${p} type="button" class=${"tl-key" + (here ? " on" : "")}
            aria-label=${here ? `position ${p}: moved` : `position ${p}: follows the hand`}
            title=${row && row.missing ? "no point on this frame of the base" : here ? "moved by you; Del follows the hand again" : "follows the hand"}
            onClick=${() => onSeek(p)}>
            <span class=${"tl-diamond" + (here ? " on" : "") + (row && row.missing ? " warn" : "")}></span>
            <span class="tl-num">${here ? label(offsetOf(row)) : row && row.missing ? "no point" : ""}</span>
          </button>`;
        })}
      </div>
      <div class="tl-row" style=${`grid-template-columns: ${columns}`}>
        ${positions.map((p) => {
          const row = rows[p];
          return html`<button key=${p} type="button" disabled=${!row}
            class=${"tl-order " + (row ? row.z : "none")}
            title="in front of the base or behind it, on this frame" onClick=${() => onOrder(p, row.z === "behind" ? "front" : "behind")}>
            ${row ? row.z : ""}
          </button>`;
        })}
      </div>`}
  </div>`;
}
