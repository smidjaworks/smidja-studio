"use strict";

// Compose's player: the base and its layers drawn where the server says they stand, and the
// selected layer dragged or turned on the frame in view. The server works out every position
// (compose.py); this only places pictures, so what is drawn is what a save will encode. `solo`
// (a layer's id, or BASE) draws that one alone and `baseHidden` leaves the base out, both only
// here; a locked layer is not dragged.

import { useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { EmptySlot } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import * as api from "./api.js";
import { BASE, fitScale, offsetOf } from "./compose_model.js";

const MAX_W = 640;
const MAX_H = 300;
// The browser's blend for each of compose's: what the server's `blended` reproduces.
const MIX = { add: "plus-lighter", multiply: "multiply" };

// How a layer is laid on what is under it, as style.
const lookOf = (row) =>
  (row.opacity != null && row.opacity < 100 ? `opacity: ${row.opacity / 100};` : "") +
  (MIX[row.blend] ? `mix-blend-mode: ${MIX[row.blend]};` : "");

// A shadow row: the ellipse the server draws, centred in its box and blurred as much.
export function ShadowShape({ row, scale }) {
  const { width, height, softness } = row.shadow;
  const left = ((row.size[0] - width) / 2) * scale;
  const top = ((row.size[1] - height) / 2) * scale;
  return html`<span class="cp-shadow" style=${`left: ${left}px; top: ${top}px; width: ${width * scale}px; height: ${height * scale}px;` +
    (softness ? `filter: blur(${softness * scale}px);` : "")}></span>`;
}

// One layer's picture: placed by where its frame's corner stands, turned about its grip.
function LayerImage({ set, row, scale, origin, selected, v, order }) {
  const [gx, gy] = row.grip;
  const style =
    `left: ${(row.x + origin[0]) * scale}px; top: ${(row.y + origin[1]) * scale}px;` +
    `width: ${row.size[0] * scale}px; height: ${row.size[1] * scale}px;` +
    `transform-origin: ${gx * scale}px ${gy * scale}px; transform: rotate(${row.rot}deg); z-index: ${order};` + lookOf(row);
  return html`<div class=${"cp-layer" + (selected ? " on" : "")} style=${style}>
    ${row.shadow
      ? html`<${ShadowShape} row=${row} scale=${scale} />`
      : html`<img class="cp-img" draggable="false" alt="" src=${api.compose.layerUrl(set, row.file, v)}
         style=${row.flip ? "transform: scaleX(-1)" : ""} />`}
  </div>`;
}

export function ComposePlayer({
  layout, base, layers, selected, position, tool, onPlace, onTurn, showPoints, resample, v, solo = null, baseHidden = false,
}) {
  const box = useRef(null);
  const [live, setLive] = useState(null);
  if (!layout) return html`<${EmptySlot} className="stage-slot" icon=${IconFilm}>nothing to show yet<//>`;

  const { size, origin } = layout.canvas;
  const scale = fitScale(size, MAX_W, MAX_H);
  const index = layout.base[position] ?? 0;
  const rowOf = (layer) => (layout.layers[layer.id] || [])[position] || null;
  // While the layer is held, it stands where the pointer has put it, not where the server last said.
  const placed = (layer, row) => {
    if (!row || !live || live.id !== layer.id) return row;
    const x = row.hand[0] + live.dx - row.grip[0];
    const y = row.hand[1] + live.dy - row.grip[1];
    return { ...row, x, y, rot: live.rot };
  };

  const drawn = layers
    .filter((layer) => !solo || layer.id === solo)
    .map((layer) => ({ layer, row: placed(layer, rowOf(layer)) }))
    .filter(({ row }) => row);
  const behind = drawn.filter(({ row }) => row.z === "behind");
  const front = drawn.filter(({ row }) => row.z !== "behind");
  const current = layers.find((layer) => layer.id === selected && !layer.lock);
  const showBase = solo ? solo === BASE : !baseHidden;
  const currentRow = current && rowOf(current);

  const down = (event) => {
    if (!currentRow || event.button !== 0) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    const rect = box.current.getBoundingClientRect();
    const start = offsetOf(currentRow);
    // The grip's place on the page, which a turn is measured about.
    const centre = [
      rect.left + (currentRow.hand[0] + start.dx + origin[0]) * scale,
      rect.top + (currentRow.hand[1] + start.dy + origin[1]) * scale,
    ];
    const grab = { at: [event.clientX, event.clientY], start, centre,
      angle: Math.atan2(event.clientY - centre[1], event.clientX - centre[0]) };
    event.currentTarget._grab = grab;
    setLive({ id: current.id, ...start });
  };

  const move = (event) => {
    const grab = event.currentTarget._grab;
    if (!grab) return;
    if (tool === "turn") {
      const now = Math.atan2(event.clientY - grab.centre[1], event.clientX - grab.centre[0]);
      let rot = grab.start.rot + ((now - grab.angle) * 180) / Math.PI;
      if (event.shiftKey) rot = Math.round(rot / 15) * 15;
      setLive({ id: current.id, ...grab.start, rot: Math.round(rot) });
    } else {
      setLive({
        id: current.id, ...grab.start,
        dx: Math.round(grab.start.dx + (event.clientX - grab.at[0]) / scale),
        dy: Math.round(grab.start.dy + (event.clientY - grab.at[1]) / scale),
      });
    }
  };

  const up = (event) => {
    const grab = event.currentTarget._grab;
    event.currentTarget._grab = null;
    if (!grab || !live) return;
    const done = live;
    setLive(null);
    if (done.dx !== grab.start.dx || done.dy !== grab.start.dy) onPlace(done.id, { dx: done.dx, dy: done.dy });
    if (done.rot !== grab.start.rot) onTurn(done.id, done.rot);
  };

  const hand = currentRow && showPoints ? currentRow.hand : null;
  return html`<div class="checker frame cp-frame">
    <div class=${"cp-box" + (current ? " grab" : "") + (tool === "turn" ? " turn" : "")} ref=${box}
         style=${`width: ${size[0] * scale}px; height: ${size[1] * scale}px; image-rendering: ${resample === "nearest" ? "pixelated" : "auto"}`}
         onPointerDown=${down} onPointerMove=${move} onPointerUp=${up} onPointerCancel=${up}>
      ${behind.map(({ layer, row }, i) => html`<${LayerImage} key=${layer.id} set=${layer.set} row=${row}
        scale=${scale} origin=${origin} selected=${layer.id === selected} v=${v} order=${i} />`)}
      ${showBase && html`<img class="cp-img cp-base" draggable="false" alt="frame"
           src=${api.compose.baseUrl(index, v)}
           style=${`left: ${origin[0] * scale}px; top: ${origin[1] * scale}px; width: ${base.sizes[index][0] * scale}px; z-index: ${behind.length}`} />`}
      ${front.map(({ layer, row }, i) => html`<${LayerImage} key=${layer.id} set=${layer.set} row=${row}
        scale=${scale} origin=${origin} selected=${layer.id === selected} v=${v} order=${behind.length + 1 + i} />`)}
      ${hand && html`<span class="cp-point hand" title="the point it rides"
        style=${`left: ${(hand[0] + origin[0]) * scale}px; top: ${(hand[1] + origin[1]) * scale}px`}></span>`}
    </div>
  </div>`;
}
