"use strict";

// "compare methods": the workspace swapped for the active frame keyed every
// way background-remover can, side by side. Every tile shows the same spot
// at the same zoom -- drag or wheel any one and they all follow -- so an edge
// can be judged across methods. "use this" hands the method back to the page,
// which sets the panel to it and keys the frames the button would.
//
// The tiles are the server's own key (the route the panel's button uses),
// under the panel's other knobs, so tolerance and colour still count here.

import { useEffect, useLayoutEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../html.js";
import * as api from "../../api.js";
import { imageDataOf } from "./pixels.js";

// What is compared: a method, and whether it snaps to the art's grid first.
export const VARIANTS = [
  { id: "smooth", method: "smooth", grid: "off", label: "smooth" },
  { id: "pixel", method: "pixel", grid: "off", label: "pixel" },
  { id: "pixel-grid", method: "pixel", grid: "auto", label: "pixel · grid" },
  { id: "halo", method: "halo", grid: "off", label: "halo" },
  { id: "halo-grid", method: "halo", grid: "auto", label: "halo · grid" },
  { id: "checker", method: "checker", grid: "auto", label: "checker · grid" },
  { id: "outline", method: "outline", grid: "auto", label: "outline · grid" },
];

const MIN_ZOOM = 0.25;
const MAX_ZOOM = 32;
// Sliders fire on every step; wait for the hand to rest before keying seven times.
const SETTLE_MS = 250;

// What the keyed picture says about itself: how much went, how much half-went.
function measure(data) {
  let gone = 0;
  let faded = 0;
  const px = data.data;
  for (let i = 3; i < px.length; i += 4) {
    gone += 255 - px[i];
    if (px[i] > 0 && px[i] < 255) faded += 1;
  }
  return { cleared: gone / (255 * (px.length / 4)), faded };
}

function useKeyedTiles(index, knobsFor, baseKey) {
  const [tiles, setTiles] = useState({});
  useEffect(() => {
    let cancelled = false;
    const urls = [];
    setTiles({});
    const timer = setTimeout(() => {
      VARIANTS.forEach((variant) => {
        api.edit
          .keyed(index, knobsFor(variant))
          .then(async (blob) => {
            const stats = measure(await imageDataOf(blob));
            const url = URL.createObjectURL(blob);
            urls.push(url);
            if (cancelled) return;
            setTiles((was) => ({ ...was, [variant.id]: { url, ...stats } }));
          })
          .catch((error) => {
            if (!cancelled) setTiles((was) => ({ ...was, [variant.id]: { error: error.message || String(error) } }));
          });
      });
    }, SETTLE_MS);
    return () => {
      cancelled = true;
      clearTimeout(timer);
      urls.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [index, baseKey]);
  return tiles;
}

export function CompareView({ index, frame, frameCount, knobsFor, baseKey, inUse, busy, onUse, onClose }) {
  const tiles = useKeyedTiles(index, knobsFor, baseKey);
  const [view, setView] = useState({ z: 1, cx: frame.width / 2, cy: frame.height / 2 });
  const grid = useRef(null);
  const drag = useRef(null);

  // Fit the whole frame in a tile the first time, as the workspace fits it.
  useLayoutEffect(() => {
    const tile = grid.current && grid.current.querySelector(".compare-view");
    if (!tile) return;
    let z = Math.min((tile.clientWidth - 16) / frame.width, (tile.clientHeight - 16) / frame.height);
    z = z >= 1 ? Math.floor(z) : Math.max(MIN_ZOOM, z);
    setView({ z, cx: frame.width / 2, cy: frame.height / 2 });
  }, [frame.width, frame.height]);

  const zoomAt = (factor, event) => {
    const r = event.currentTarget.getBoundingClientRect();
    const dx = event.clientX - r.left - r.width / 2;
    const dy = event.clientY - r.top - r.height / 2;
    setView((v) => {
      const z = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, v.z * factor));
      // Keep the pixel under the pointer where it is.
      const px = v.cx + dx / v.z;
      const py = v.cy + dy / v.z;
      return { z, cx: px - dx / z, cy: py - dy / z };
    });
  };
  const onWheel = (event) => {
    event.preventDefault();
    zoomAt(event.deltaY < 0 ? 1.25 : 0.8, event);
  };
  const onPointerDown = (event) => {
    if (event.button !== 0 && event.button !== 1) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = { x: event.clientX, y: event.clientY };
  };
  const onPointerMove = (event) => {
    if (!drag.current) return;
    const dx = event.clientX - drag.current.x;
    const dy = event.clientY - drag.current.y;
    drag.current = { x: event.clientX, y: event.clientY };
    setView((v) => ({ ...v, cx: v.cx - dx / v.z, cy: v.cy - dy / v.z }));
  };
  const onPointerUp = () => {
    drag.current = null;
  };
  const zoomCentre = (factor) => setView((v) => ({ ...v, z: Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, v.z * factor)) }));

  // A method that refused this frame (a checkerboard key on a flat border)
  // leaves the grid and says why in the header, so the rest stay in two rows.
  const refused = VARIANTS.filter((v) => tiles[v.id] && tiles[v.id].error);
  const shown = VARIANTS.filter((v) => !refused.includes(v));
  const columns = `grid-template-columns:repeat(${shown.length > 6 ? 4 : 3}, minmax(0, 1fr))`;

  const picture = `width:${frame.width * view.z}px;height:${frame.height * view.z}px;` +
    `transform:translate(${-view.cx * view.z}px, ${-view.cy * view.z}px)`;

  return html`<div class="compare">
    <div class="compare-head">
      <span class="compare-title">compare methods</span>
      <span class="compare-meta">frame ${index + 1}/${frameCount} · drag or scroll any tile and they all follow</span>
      <span class="grow"></span>
      ${refused.map((v) => html`<span key=${v.id} class="compare-meta compare-refused" title=${tiles[v.id].error}>
        ${v.label}: ${tiles[v.id].error.split(";")[0]}
      </span>`)}
      <span class="zoom-box">
        <button title="zoom out" onClick=${() => zoomCentre(1 / 1.5)}>−</button>
        <span class="zoom-label">${Math.round(view.z * 100)}%</span>
        <button title="zoom in" onClick=${() => zoomCentre(1.5)}>+</button>
      </span>
      <button class="btn tonal small" onClick=${onClose}>close</button>
    </div>
    <div class="compare-grid" ref=${grid} style=${columns}>
      ${shown.map((variant) => {
        const tile = tiles[variant.id];
        const on = inUse === variant.id;
        return html`<div key=${variant.id} class=${"compare-tile" + (on ? " on" : "")} data-variant=${variant.id}>
          <div
            class="compare-view"
            onWheel=${onWheel}
            onPointerDown=${onPointerDown}
            onPointerMove=${onPointerMove}
            onPointerUp=${onPointerUp}
            onPointerCancel=${onPointerUp}
          >
            ${tile && tile.url && html`<img src=${tile.url} alt=${variant.label + " on this frame"} style=${picture} draggable="false" />`}
            ${!tile && html`<span class="compare-note">keying…</span>`}
          </div>
          <div class="compare-foot">
            <span class="compare-name">${variant.label}</span>
            <span class="compare-stat">
              ${tile && tile.url ? `${Math.round(tile.cleared * 100)}% cleared${tile.faded ? ` · ${tile.faded} faded` : ""}` : ""}
            </span>
            <span class="grow"></span>
            <button
              class=${"btn small " + (on ? "filled" : "tonal")}
              disabled=${busy || !tile || !tile.url}
              onClick=${() => onUse(variant)}
            >${on ? "in use" : "use this"}</button>
          </div>
        </div>`;
      })}
    </div>
  </div>`;
}
