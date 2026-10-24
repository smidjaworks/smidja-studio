"use strict";

// The level drawn in game pixels, scaled to the view: the area's layers behind (each shifted for the
// camera by its scroll, so a slow far layer lags), the sprites at their feet, the markers, the tile
// grid and the camera's frame. Sprites and markers are dragged here; everything else is the editor's.
//
// A sprite stands on its pivot (edit's anchors; the bottom centre when none was set) at (x, y). It is
// drawn as tall as the level's `actor_h` makes a character's standing height, times its own scale, so
// two characters drawn at different sheet sizes still stand in the level at the size the game wants.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";

// How many game pixels one sheet pixel of this sprite becomes.
export function spriteScale(level, sprite, slot) {
  const first = slot?.draw?.frames[0];
  const base = slot?.standing || first?.sh || 32;
  return (level.actor_h / base) * (sprite.scale || 1);
}

// The frame a sprite shows `ms` into its animation.
function frameAt(draw, ms) {
  const total = draw.durations.reduce((a, b) => a + b, 0);
  if (!total || draw.frames.length < 2) return 0;
  let t = draw.loop ? ms % total : Math.min(ms, total - 1);
  for (let i = 0; i < draw.durations.length; i++) {
    if (t < draw.durations[i]) return i;
    t -= draw.durations[i];
  }
  return draw.frames.length - 1;
}

// Where a sprite's picture sits around its feet, in game pixels.
export function spriteRect(level, sprite, slot) {
  const draw = slot?.draw;
  if (!draw) return { left: sprite.x - 8, top: sprite.y - 24, width: 16, height: 24 };
  const s = spriteScale(level, sprite, slot);
  const f = draw.frames[0];
  return { left: sprite.x - f.pivot[0] * s, top: sprite.y - f.pivot[1] * s, width: f.sw * s, height: f.sh * s };
}

function Sprite({ level, sprite, slot, ms, selected, onDown }) {
  const draw = slot?.draw;
  const box = spriteRect(level, sprite, slot);
  const label = `${sprite.name || slot?.owner || "sprite"}${slot ? ` · ${slot.animation}` : ""}`;
  const cls = "lv-sprite" + (selected ? " on" : "") + (draw ? "" : " none") + (slot && slot.status !== "approved" ? " unapproved" : "");
  if (!draw) {
    return html`<div class=${cls} title=${slot ? `${label}: no sheet yet` : `${label}: its slot is gone`}
      style=${`left:${box.left}px;top:${box.top}px;width:${box.width}px;height:${box.height}px`} onPointerDown=${onDown}></div>`;
  }
  const s = spriteScale(level, sprite, slot);
  const f = draw.frames[frameAt(draw, ms)];
  const pivot = draw.frames[0].pivot;
  return html`<div class=${cls} title=${label}
    style=${`left:${box.left}px;top:${box.top}px;width:${box.width}px;height:${box.height}px;` +
      (sprite.flip ? `transform:scaleX(-1);transform-origin:${pivot[0] * s}px 0;` : "")} onPointerDown=${onDown}>
    <span style=${`left:${f.ox * s}px;top:${f.oy * s}px;width:${f.w * s}px;height:${f.h * s}px;` +
      `background-image:url("${draw.image}");background-size:${draw.sheet_w * s}px ${draw.sheet_h * s}px;` +
      `background-position:${-f.x * s}px ${-f.y * s}px`}></span>
  </div>`;
}

function Layer({ layer, level, cameraX }) {
  if (!layer.image) return null;
  const scroll = layer.scroll ?? layer.suggested;
  // The camera has moved cameraX; a layer at speed s has moved only s of that, so it sits further on.
  const shift = cameraX * (1 - scroll);
  return html`<div class="lv-layer" title=${layer.name}
    style=${`background-image:url("${layer.image}");background-repeat:${layer.tileable ? "repeat-x" : "no-repeat"};` +
      `background-size:auto ${level.h}px;background-position:${shift}px 0`}></div>`;
}

// `selection` is {kind: "sprite"|"marker", index}; `onMove(kind, index, x, y)` while dragging,
// `onDone()` when let go.
export function LevelCanvas({ level, layers, hidden, slotOf, selection, onSelect, onMove, onDone, zoom, cameraX, grid, snap, animate }) {
  const [ms, setMs] = useState(0);
  const drag = useRef(null);
  useEffect(() => {
    if (!animate) return undefined;
    const start = performance.now();
    const timer = setInterval(() => setMs(performance.now() - start), 50);
    return () => clearInterval(timer);
  }, [animate]);

  const snapped = (x, y) => {
    if (!snap) return [Math.round(x), Math.round(y)];
    const half = level.tile / 2;
    return [Math.round(x / half) * half, Math.round(y / level.tile) * level.tile];
  };
  const down = (kind, index, item) => (e) => {
    e.stopPropagation();
    if (e.button !== 0) return;
    onSelect({ kind, index });
    e.currentTarget.closest(".lv-stage").setPointerCapture(e.pointerId);
    drag.current = { kind, index, px: e.clientX, py: e.clientY, x: item.x, y: item.y, moved: false };
  };
  const move = (e) => {
    const d = drag.current;
    if (!d) return;
    const dx = (e.clientX - d.px) / zoom;
    const dy = (e.clientY - d.py) / zoom;
    if (!d.moved && Math.abs(dx) + Math.abs(dy) < 2 / zoom) return;
    d.moved = true;
    const [x, y] = snapped(d.x + dx, d.y + dy);
    onMove(d.kind, d.index, Math.max(0, Math.min(level.w, x)), Math.max(0, Math.min(level.h, y)));
  };
  const up = () => {
    if (drag.current?.moved) onDone();
    drag.current = null;
  };

  const drawn = layers.filter((l) => l.drawn && !hidden.has(l.id));
  return html`<div class="lv-stage" style=${`width:${level.w * zoom}px;height:${level.h * zoom}px`}
    onPointerDown=${() => onSelect(null)} onPointerMove=${move} onPointerUp=${up} onPointerCancel=${up}>
    <div class="lv-world" style=${`width:${level.w}px;height:${level.h}px;transform:scale(${zoom})`}>
      ${drawn.map((l) => html`<${Layer} key=${l.id} layer=${l} level=${level} cameraX=${cameraX} />`)}
      ${grid && html`<div class="lv-grid" style=${`background-size:${level.tile}px ${level.tile}px`}></div>`}
      ${!hidden.has("sprites") && level.sprites.map((sprite, i) => html`<${Sprite} key=${i} level=${level} sprite=${sprite}
        slot=${slotOf(sprite.animation_id)} ms=${animate ? ms + i * 137 : 0}
        selected=${selection?.kind === "sprite" && selection.index === i} onDown=${down("sprite", i, sprite)} />`)}
      ${!hidden.has("markers") && level.markers.map((m, i) => html`<div key=${i}
        class=${"lv-marker" + (selection?.kind === "marker" && selection.index === i ? " on" : "")}
        style=${`left:${m.x}px;top:${m.y}px`} onPointerDown=${down("marker", i, m)} title=${`${m.name} · ${m.x}, ${m.y}`}>
        <span>${m.name}</span></div>`)}
      <div class="lv-camera" style=${`left:${cameraX}px;width:${level.view_w}px;height:${Math.min(level.view_h, level.h)}px;top:${Math.max(0, level.h - level.view_h)}px`}></div>
    </div>
  </div>`;
}

// The level as a strip under the canvas: the camera's frame is dragged along it.
export function ScreenStrip({ level, layers, cameraX, onCamera }) {
  const ref = useRef(null);
  const max = Math.max(0, level.w - level.view_w);
  const at = (e) => {
    const box = ref.current.getBoundingClientRect();
    const x = ((e.clientX - box.left) / box.width) * level.w - level.view_w / 2;
    onCamera(Math.round(Math.max(0, Math.min(max, x))));
  };
  const back = layers.find((l) => l.drawn && l.image);
  return html`<div class="lv-strip" ref=${ref} role="slider" tabindex="0" aria-label="camera" aria-valuemin="0"
    aria-valuemax=${max} aria-valuenow=${cameraX}
    style=${back ? `background-image:url("${back.image}")` : ""}
    onPointerDown=${(e) => { e.currentTarget.setPointerCapture(e.pointerId); at(e); }}
    onPointerMove=${(e) => e.buttons & 1 && at(e)}
    onKeyDown=${(e) => {
      const step = e.shiftKey ? level.view_w : level.tile;
      if (e.key === "ArrowLeft") { e.preventDefault(); onCamera(Math.max(0, cameraX - step)); }
      if (e.key === "ArrowRight") { e.preventDefault(); onCamera(Math.min(max, cameraX + step)); }
    }}>
    ${Array.from({ length: Math.max(0, Math.ceil(level.w / level.view_w) - 1) }, (_, i) =>
      html`<span key=${i} class="lv-strip-cut" style=${`left:${((i + 1) * level.view_w * 100) / level.w}%`}></span>`)}
    <span class="lv-strip-cam" style=${`left:${(cameraX * 100) / level.w}%;width:${(level.view_w * 100) / level.w}%`}></span>
  </div>`;
}
