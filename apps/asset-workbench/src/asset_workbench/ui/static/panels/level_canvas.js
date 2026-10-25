"use strict";

// The level drawn in game pixels, scaled to the view: the area's layers behind (each shifted for the
// camera by its scroll, so a slow far layer lags), the tiles, the props and sprites at their feet,
// the layers in front, the markers, the tile grid and the camera's frame. Sprites, props and markers
// are dragged here; a right click asks the editor for a menu (on a thing, or on the level where it
// was pressed). Everything else is the editor's.
//
// A prop is a picture standing on its bottom centre at (x, y), its own pixels times its scale. Those
// marked `front` are drawn over the characters, the others behind them.
//
// A sprite stands on its pivot (edit's anchors; the bottom centre when none was set) at (x, y). It is
// drawn as tall as the level's `actor_h` makes a character's standing height, times its own scale, so
// two characters drawn at different sheet sizes still stand in the level at the size the game wants.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { TileLayerCanvas, boxOf, cellsBetween, eraseAt, fillFrom, stampAt } from "./level_tiles.js";
import { clamp } from "../lib/format.js";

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

function Sprite({ level, sprite, slot, ms, selected, onDown, onMenu }) {
  const draw = slot?.draw;
  const box = spriteRect(level, sprite, slot);
  const label = `${sprite.name || slot?.owner || "sprite"}${slot ? ` · ${slot.animation}` : ""}`;
  const cls = "lv-sprite" + (selected ? " on" : "") + (draw ? "" : " none") + (slot && slot.status !== "approved" ? " unapproved" : "");
  if (!draw) {
    return html`<div class=${cls} title=${slot ? `${label}: no sheet yet` : `${label}: its slot is gone`}
      style=${`left:${box.left}px;top:${box.top}px;width:${box.width}px;height:${box.height}px`} onPointerDown=${onDown}
      onContextMenu=${onMenu}></div>`;
  }
  const s = spriteScale(level, sprite, slot);
  const f = draw.frames[frameAt(draw, ms)];
  const pivot = draw.frames[0].pivot;
  return html`<div class=${cls} title=${label}
    style=${`left:${box.left}px;top:${box.top}px;width:${box.width}px;height:${box.height}px;` +
      (sprite.flip ? `transform:scaleX(-1);transform-origin:${pivot[0] * s}px 0;` : "")} onPointerDown=${onDown} onContextMenu=${onMenu}>
    <span style=${`left:${f.ox * s}px;top:${f.oy * s}px;width:${f.w * s}px;height:${f.h * s}px;` +
      `background-image:url("${draw.image}");background-size:${draw.sheet_w * s}px ${draw.sheet_h * s}px;` +
      `background-position:${-f.x * s}px ${-f.y * s}px`}></span>
  </div>`;
}

// Where a prop's picture sits around its feet, in game pixels.
export function propRect(prop) {
  const d = prop.draw;
  const w = (d ? d.w : 24) * (d ? prop.scale : 1);
  const h = (d ? d.h : 24) * (d ? prop.scale : 1);
  return { left: prop.x - w / 2, top: prop.y - h, width: w, height: h };
}

function Prop({ prop, selected, onDown, onMenu }) {
  const box = propRect(prop);
  const cls = "lv-prop" + (selected ? " on" : "") + (prop.draw ? "" : " none");
  return html`<div class=${cls} title=${prop.draw ? prop.name || "prop" : `${prop.name || "prop"}: its picture is gone`}
    style=${`left:${box.left}px;top:${box.top}px;width:${box.width}px;height:${box.height}px;` +
      (prop.draw ? `background-image:url("${prop.draw.image}");` : "") + (prop.flip ? "transform:scaleX(-1);" : "")}
    onPointerDown=${onDown} onContextMenu=${onMenu}></div>`;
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

// `selection` is {kind: "sprite"|"prop"|"marker", index}; `onMove(kind, index, x, y)` while dragging,
// `onDone()` when let go (a drag or a paint stroke). `tileImage(layer)` is a tile layer's tileset
// picture. `paint`, while a tile layer is selected, turns the pointer into its tool: {index, tool,
// stamp, onEdit(fn(map, bounds)), onPick(stamp)}; `onBegin()` before a drag or a stroke changes anything.
// `player` (play mode) is the body being played, {x, y, facing, ms, box, slot, mirrored, boxes}: the
// stage then shows only the camera's view, following it, and takes no pointer; alt-click picks the tile under it.
// `onMenu({kind, index, at})` on a right click: `kind` "level" with `point` (game px) on the level itself.
export function LevelCanvas({ level, layers, hidden, slotOf, selection, onSelect, onMove, onDone, zoom, cameraX, grid, snap, animate,
  tileImage, paint, showSeams, onBegin, player, onMenu }) {
  const [ms, setMs] = useState(0);
  const [hover, setHover] = useState(null);
  const drag = useRef(null);
  const stroke = useRef(null);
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
    if (!d.moved) onBegin();
    d.moved = true;
    const [x, y] = snapped(d.x + dx, d.y + dy);
    onMove(d.kind, d.index, clamp(x, 0, level.w), clamp(y, 0, level.h));
  };
  const menu = (kind, index) => (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (!onMenu || player) return;
    if (kind !== "level") onSelect({ kind, index });
    const box = e.currentTarget.closest(".lv-stage").getBoundingClientRect();
    const point = { x: clamp(Math.round((e.clientX - box.left) / zoom), 0, level.w), y: clamp(Math.round((e.clientY - box.top) / zoom), 0, level.h) };
    onMenu({ kind, index, point, at: { x: e.clientX, y: e.clientY } });
  };
  const up = () => {
    if (drag.current?.moved) onDone();
    drag.current = null;
    if (stroke.current) {
      const s = stroke.current;
      stroke.current = null;
      if (s.tool === "box" && hover) paint.onEdit((map, bounds) => boxOf(map, bounds, paint.stamp, s.x, s.y, hover[0], hover[1]));
      onDone();
    }
  };

  // ---- painting a tile layer ----
  const cellAt = (e) => {
    const box = e.currentTarget.getBoundingClientRect();
    return [Math.floor((e.clientX - box.left) / zoom / level.tile), Math.floor((e.clientY - box.top) / zoom / level.tile)];
  };
  const touch = (x, y) => {
    if (paint.tool === "erase") paint.onEdit((map) => eraseAt(map, x, y));
    else if (paint.tool === "brush") paint.onEdit((map, bounds) => stampAt(map, bounds, paint.stamp, x, y));
  };
  const paintDown = (e) => {
    if (e.button !== 0) return;
    const [x, y] = cellAt(e);
    if (e.altKey) {
      const found = level.tiles[paint.index].cells.find((c) => c[0] === x && c[1] === y);
      if (found) paint.onPick({ tx: found[2], ty: found[3], w: 1, h: 1 });
      return;
    }
    if (!paint.stamp && paint.tool !== "erase") return;
    e.currentTarget.setPointerCapture(e.pointerId);
    onBegin();
    stroke.current = { tool: paint.tool, x, y, last: [x, y] };
    setHover([x, y]);
    if (paint.tool === "fill") paint.onEdit((map, bounds) => fillFrom(map, bounds, paint.stamp, x, y));
    else touch(x, y);
  };
  const paintMove = (e) => {
    const [x, y] = cellAt(e);
    if (!hover || hover[0] !== x || hover[1] !== y) setHover([x, y]);
    const s = stroke.current;
    if (!s || (s.tool !== "brush" && s.tool !== "erase") || (s.last[0] === x && s.last[1] === y)) return;
    for (const [cx, cy] of cellsBetween(s.last[0], s.last[1], x, y)) touch(cx, cy);
    s.last = [x, y];
  };

  const drawn = layers.filter((l) => l.drawn && !hidden.has(l.id));
  const props = level.props || [];
  const propAt = (front) => !hidden.has("props") && props.map((prop, i) => !!prop.front === front && html`<${Prop} key=${"p" + i} prop=${prop}
    selected=${selection?.kind === "prop" && selection.index === i} onDown=${down("prop", i, prop)} onMenu=${menu("prop", i)} />`);
  const painting = !!paint;
  const t = level.tile;
  const ghost = painting && hover && (stroke.current?.tool === "box"
    ? { left: Math.min(stroke.current.x, hover[0]), top: Math.min(stroke.current.y, hover[1]),
        w: Math.abs(hover[0] - stroke.current.x) + 1, h: Math.abs(hover[1] - stroke.current.y) + 1 }
    : { left: hover[0], top: hover[1], w: paint.tool === "erase" || !paint.stamp ? 1 : paint.stamp.w, h: paint.tool === "erase" || !paint.stamp ? 1 : paint.stamp.h });
  const top = Math.max(0, level.h - level.view_h);
  const stage = player
    ? `width:${level.view_w * zoom}px;height:${Math.min(level.view_h, level.h) * zoom}px`
    : `width:${level.w * zoom}px;height:${level.h * zoom}px`;
  const world = player
    ? `transform:scale(${zoom}) translate(${-cameraX}px, ${-top}px)`
    : `transform:scale(${zoom})`;
  return html`<div class=${"lv-stage" + (painting ? " painting" : "") + (player ? " playing" : "")} style=${stage}
    onPointerDown=${player ? null : painting ? paintDown : () => onSelect(null)} onPointerMove=${player ? null : painting ? (e) => paintMove(e) : move}
    onPointerUp=${up} onPointerCancel=${up} onPointerLeave=${() => painting && !stroke.current && setHover(null)}
    onContextMenu=${player ? null : menu("level", -1)}>
    <div class="lv-world" style=${`width:${level.w}px;height:${level.h}px;${world}`}>
      ${drawn.filter((l) => !l.front).map((l) => html`<${Layer} key=${l.id} layer=${l} level=${level} cameraX=${cameraX} />`)}
      ${(level.tiles || []).map((layer, i) => !hidden.has(`tiles:${i}`) && html`<${TileLayerCanvas} key=${"t" + i} layer=${layer}
        level=${level} image=${tileImage(layer)} showSeams=${showSeams && (!painting || paint.index === i)} />`)}
      ${grid && html`<div class="lv-grid" style=${`background-size:${level.tile}px ${level.tile}px`}></div>`}
      ${ghost && html`<div class=${"lv-ghost" + (paint.tool === "erase" ? " erase" : "")}
        style=${`left:${ghost.left * t}px;top:${ghost.top * t}px;width:${ghost.w * t}px;height:${ghost.h * t}px`}></div>`}
      ${propAt(false)}
      ${!hidden.has("sprites") && level.sprites.map((sprite, i) => html`<${Sprite} key=${i} level=${level} sprite=${sprite}
        slot=${slotOf(sprite.animation_id)} ms=${animate ? ms + i * 137 : 0}
        selected=${selection?.kind === "sprite" && selection.index === i} onDown=${down("sprite", i, sprite)} onMenu=${menu("sprite", i)} />`)}
      ${propAt(true)}
      ${drawn.filter((l) => l.front).map((l) => html`<${Layer} key=${l.id} layer=${l} level=${level} cameraX=${cameraX} />`)}
      ${!hidden.has("markers") && level.markers.map((m, i) => html`<div key=${i}
        class=${"lv-marker" + (selection?.kind === "marker" && selection.index === i ? " on" : "")}
        style=${`left:${m.x}px;top:${m.y}px`} onPointerDown=${down("marker", i, m)} onContextMenu=${menu("marker", i)}
        title=${`${m.name} · ${m.x}, ${m.y}`}>
        <span>${m.name}</span></div>`)}
      ${player && player.slot && html`<${Sprite} level=${level} slot=${player.slot} ms=${player.ms}
        sprite=${{ x: player.x, y: player.y, scale: 1, flip: player.mirrored, name: player.slot.owner }} />`}
      ${player && player.boxes && html`<div class="lv-box" style=${`left:${player.box.left}px;top:${player.box.top}px;width:${player.box.width}px;height:${player.box.height}px`}></div>`}
      ${!player && html`<div class="lv-camera" style=${`left:${cameraX}px;width:${level.view_w}px;height:${Math.min(level.view_h, level.h)}px;top:${Math.max(0, level.h - level.view_h)}px`}></div>`}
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
    onCamera(Math.round(clamp(x, 0, max)));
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
