// What the level's canvas (canvas.tsx) draws: a sprite on its feet, a prop, a background layer
// shifted for the camera, and the camera's strip under the canvas.
//
// A prop is a picture standing on its bottom centre at (x, y), its own pixels times its scale. A
// sprite stands on its pivot (edit's anchors; the bottom centre when none was set) at (x, y). It is
// drawn as tall as the level's `actor_h` makes a character's standing height, times its own scale, so
// two characters drawn at different sheet sizes still stand in the level at the size the game wants.

import type { JSX } from "preact";
import { useRef } from "../../vendor/hooks.module.js";
import { clamp } from "../../lib/format.js";
import { TileLayerCanvas } from "./tiles.js";
import type { Paint, Player } from "./canvas.js";
import { cameraMax } from "./model.js";
import type { Layer, Level, Prop, Slot, SlotDraw, TileLayer } from "./model.js";
import { t } from "../../lib/i18n.js";

export type Rect = { left: number; top: number; width: number; height: number };
// What a sprite is drawn from: a placed one, or the body being played.
type Drawn = { x: number; y: number; scale: number; flip: boolean; name: string };

// How many game pixels one sheet pixel of this sprite becomes.
function spriteScale(level: Level, sprite: Drawn, slot: Slot | null): number {
  const first = slot?.draw?.frames[0];
  const base = slot?.standing || first?.sh || 32;
  return (level.actor_h / base) * (sprite.scale || 1);
}

// The frame a sprite shows `ms` into its animation.
function frameAt(draw: SlotDraw, ms: number): number {
  const total = draw.durations.reduce((a, b) => a + b, 0);
  if (!total || draw.frames.length < 2) return 0;
  let left = draw.loop ? ms % total : Math.min(ms, total - 1);
  for (let i = 0; i < draw.durations.length; i++) {
    if (left < draw.durations[i]) return i;
    left -= draw.durations[i];
  }
  return draw.frames.length - 1;
}

// Where a sprite's picture sits around its feet, in game pixels.
function spriteRect(level: Level, sprite: Drawn, slot: Slot | null): Rect {
  const draw = slot?.draw;
  if (!draw) return { left: sprite.x - 8, top: sprite.y - 24, width: 16, height: 24 };
  const scale = spriteScale(level, sprite, slot);
  const first = draw.frames[0];
  return { left: sprite.x - first.pivot[0] * scale, top: sprite.y - first.pivot[1] * scale, width: first.sw * scale, height: first.sh * scale };
}

const boxStyle = (box: Rect): string => `left:${box.left}px;top:${box.top}px;width:${box.width}px;height:${box.height}px`;

type PointerHandler = (e: PointerEvent) => void;
type MenuHandler = (e: MouseEvent) => void;
type SpriteViewProps = { level: Level; sprite: Drawn; slot: Slot | null; ms: number; isSelected?: boolean; onDown?: PointerHandler; onMenu?: MenuHandler };

// The frame showing, cut out of the sheet.
function SpriteFrame({ draw, ms, scale }: { draw: SlotDraw; ms: number; scale: number }): JSX.Element {
  const frame = draw.frames[frameAt(draw, ms)];
  return <span style={`left:${frame.ox * scale}px;top:${frame.oy * scale}px;width:${frame.w * scale}px;height:${frame.h * scale}px;` +
    `background-image:url("${draw.image}");background-size:${(draw.sheet_w ?? 0) * scale}px ${(draw.sheet_h ?? 0) * scale}px;` +
    `background-position:${-frame.x * scale}px ${-frame.y * scale}px`}></span>;
}

export function SpriteView({ level, sprite, slot, ms, isSelected = false, onDown, onMenu }: SpriteViewProps): JSX.Element {
  const draw = slot?.draw;
  const box = spriteRect(level, sprite, slot);
  const label = `${sprite.name || slot?.owner || t("sprite")}${slot ? ` · ${slot.animation}` : ""}`;
  const cls = "lv-sprite" + (isSelected ? " on" : "") + (draw ? "" : " none") + (slot && slot.status !== "approved" ? " unapproved" : "");
  if (!draw) {
    return <div class={cls} title={slot ? t("{name}: no sheet yet", { name: label }) : t("{name}: its slot is gone", { name: label })}
      style={boxStyle(box)} onPointerDown={onDown} onContextMenu={onMenu}></div>;
  }
  const scale = spriteScale(level, sprite, slot);
  const pivot = draw.frames[0].pivot;
  return (
    <div class={cls} title={label} style={boxStyle(box) + ";" + (sprite.flip ? `transform:scaleX(-1);transform-origin:${pivot[0] * scale}px 0;` : "")}
      onPointerDown={onDown} onContextMenu={onMenu}>
      <SpriteFrame draw={draw} ms={ms} scale={scale} />
    </div>
  );
}

// Where a prop's picture sits around its feet, in game pixels.
export function propRect(prop: Prop): Rect {
  const draw = prop.draw;
  const width = (draw ? draw.w : 24) * (draw ? prop.scale : 1);
  const height = (draw ? draw.h : 24) * (draw ? prop.scale : 1);
  return { left: prop.x - width / 2, top: prop.y - height, width, height };
}

type PropViewProps = { prop: Prop; isSelected: boolean; onDown: PointerHandler; onMenu: MenuHandler };

export function PropView({ prop, isSelected, onDown, onMenu }: PropViewProps): JSX.Element {
  const cls = "lv-prop" + (isSelected ? " on" : "") + (prop.draw ? "" : " none");
  return <div class={cls} title={prop.draw ? prop.name || t("prop") : t("{name}: its picture is gone", { name: prop.name || t("prop") })}
    style={boxStyle(propRect(prop)) + ";" + (prop.draw ? `background-image:url("${prop.draw.image}");` : "") + (prop.flip ? "transform:scaleX(-1);" : "")}
    onPointerDown={onDown} onContextMenu={onMenu}></div>;
}

export function LayerView({ layer, level, cameraX }: { layer: Layer; level: Level; cameraX: number }): JSX.Element | null {
  if (!layer.image) return null;
  const scroll = layer.scroll ?? layer.suggested;
  // The camera has moved cameraX; a layer at speed s has moved only s of that, so it sits further on.
  const shift = cameraX * (1 - scroll);
  return <div class="lv-layer" title={layer.name}
    style={`background-image:url("${layer.image}");background-repeat:${layer.tileable ? "repeat-x" : "no-repeat"};` +
      `background-size:auto ${level.h}px;background-position:${shift}px 0`}></div>;
}

// The body being played, and its box when asked.
export function PlayerView({ level, player }: { level: Level; player: Player }): JSX.Element {
  return (
    <>
      {player.slot && <SpriteView level={level} slot={player.slot} ms={player.ms}
        sprite={{ x: player.x, y: player.y, scale: 1, flip: player.mirrored, name: player.slot.owner }} />}
      {player.boxes && <div class="lv-box" style={`left:${player.box.left}px;top:${player.box.top}px;width:${player.box.width}px;height:${player.box.height}px`}></div>}
    </>
  );
}

type TileLayersProps = { level: Level; hidden: Set<string>; tileImage: (layer: TileLayer) => string | null; showSeams: boolean; paint: Paint | null };

export function TileLayers({ level, hidden, tileImage, showSeams, paint }: TileLayersProps): JSX.Element {
  return <>{(level.tiles || []).map((layer, i) => !hidden.has(`tiles:${i}`) && <TileLayerCanvas key={"t" + i} layer={layer}
    level={level} image={tileImage(layer)} showSeams={showSeams && (!paint || paint.index === i)} />)}</>;
}

type ScreenStripProps = { level: Level; layers: Layer[]; cameraX: number; onCamera: (x: number) => void };

// The level as a strip under the canvas: the camera's frame is dragged along it.
export function ScreenStrip({ level, layers, cameraX, onCamera }: ScreenStripProps): JSX.Element {
  const ref = useRef<HTMLDivElement | null>(null);
  const max = cameraMax(level);
  const moveTo = (e: PointerEvent): void => {
    const box = (ref.current as HTMLDivElement).getBoundingClientRect(); // drawn while it is pressed
    const x = ((e.clientX - box.left) / box.width) * level.w - level.view_w / 2;
    onCamera(Math.round(clamp(x, 0, max)));
  };
  const handleKeyDown = (e: KeyboardEvent): void => {
    const step = e.shiftKey ? level.view_w : level.tile;
    if (e.key === "ArrowLeft") { e.preventDefault(); onCamera(Math.max(0, cameraX - step)); }
    if (e.key === "ArrowRight") { e.preventDefault(); onCamera(Math.min(max, cameraX + step)); }
  };
  const back = layers.find((layer) => layer.drawn && layer.image);
  return (
    <div class="lv-strip" ref={ref} role="slider" tabindex={0} aria-label={t("camera")} aria-valuemin={0}
      aria-valuemax={max} aria-valuenow={cameraX} style={back ? `background-image:url("${back.image}")` : ""}
      onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); moveTo(e); }}
      onPointerMove={(e) => e.buttons & 1 && moveTo(e)} onKeyDown={handleKeyDown}>
      {Array.from({ length: Math.max(0, Math.ceil(level.w / level.view_w) - 1) }, (_, i) =>
        <span key={i} class="lv-strip-cut" style={`left:${((i + 1) * level.view_w * 100) / level.w}%`}></span>)}
      <span class="lv-strip-cam" style={`left:${(cameraX * 100) / level.w}%;width:${(level.view_w * 100) / level.w}%`}></span>
    </div>
  );
}
