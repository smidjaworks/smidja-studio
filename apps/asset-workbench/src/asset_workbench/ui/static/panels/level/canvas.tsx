// The level drawn in game pixels, scaled to the view: the area's layers behind (each shifted for the
// camera by its scroll, so a slow far layer lags), the tiles, the props and sprites at their feet,
// the layers in front, the markers, the tile grid and the camera's frame. Sprites, props and markers
// are dragged here; a right click asks the editor for a menu (on a thing, or on the level where it
// was pressed). Everything else is the editor's. What is drawn is canvas_parts.tsx; props marked
// `front` are drawn over the characters, the others behind them.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { boxOf, cellsBetween, eraseAt, fillFrom, stampAt } from "./tiles_paint.js";
import type { Bounds, CellMap, TileTool } from "./tiles_paint.js";
import { LayerView, PlayerView, PropView, SpriteView, TileLayers } from "./canvas_parts.js";
import type { Rect } from "./canvas_parts.js";
import { clamp } from "../../lib/format.js";
import { carriesHeld, heldIn } from "../../shared/shelf_drag.js";
import type { HeldThing } from "../../shared/shelf_drag.js";
import type { Layer, Level, Point, Selection, Slot, Stamp, ThingKind, TileLayer } from "./model.js";

export { ScreenStrip, propRect, spriteRect, spriteScale } from "./canvas_parts.js";

// While a tile layer is selected, the pointer is its tool.
export type Paint = {
  index: number;
  tool: TileTool;
  stamp: Stamp | null;
  onEdit: (edit: (map: CellMap, bounds: Bounds) => void) => void;
  onPick: (stamp: Stamp) => void;
};
// The body being played (play mode): the stage shows only the camera's view, following it.
export type Player = { x: number; y: number; ms: number; cameraX: number; box: Rect; slot: Slot | null; mirrored: boolean; boxes: boolean };
// A right click: `kind` "level" with `point` (game px) on the level itself; `at` the page's point.
export type CanvasMenuAsk = { kind: ThingKind | "level"; index: number; point: Point; at: Point };

type Drag = { kind: ThingKind; index: number; px: number; py: number; x: number; y: number; isMoved: boolean };
type Stroke = { tool: TileTool; x: number; y: number; last: [number, number] };

const stageOf = (e: Event): HTMLElement => ((e.currentTarget as HTMLElement).closest(".lv-stage") as HTMLElement); // drawn inside the stage

// The time an animation is into, ticking while `isOn`.
function useTicker(isOn: boolean): number {
  const [ms, setMs] = useState(0);
  useEffect(() => {
    if (!isOn) return undefined;
    const start = performance.now();
    const timer = setInterval(() => setMs(performance.now() - start), 50);
    return () => clearInterval(timer);
  }, [isOn]);
  return ms;
}

type ThingDragOptions = {
  level: Level; zoom: number; isSnapped: boolean;
  onSelect: (selection: Selection) => void; onBegin: () => void; onMove: (kind: ThingKind, index: number, x: number, y: number) => void;
};

// Dragging a sprite, a prop or a marker: `down` starts it on one, `move` follows the pointer
// (snapped to half tiles across and whole ones down), `end` answers whether it moved.
function useThingDrag({ level, zoom, isSnapped, onSelect, onBegin, onMove }: ThingDragOptions) {
  const drag = useRef<Drag | null>(null);
  const snapped = (x: number, y: number): [number, number] => {
    if (!isSnapped) return [Math.round(x), Math.round(y)];
    const half = level.tile / 2;
    return [Math.round(x / half) * half, Math.round(y / level.tile) * level.tile];
  };
  const down = (kind: ThingKind, index: number, item: Point) => (e: PointerEvent): void => {
    e.stopPropagation();
    if (e.button !== 0) return;
    onSelect({ kind, index });
    stageOf(e).setPointerCapture(e.pointerId);
    drag.current = { kind, index, px: e.clientX, py: e.clientY, x: item.x, y: item.y, isMoved: false };
  };
  const move = (e: PointerEvent): void => {
    const held = drag.current;
    if (!held) return;
    const dx = (e.clientX - held.px) / zoom;
    const dy = (e.clientY - held.py) / zoom;
    if (!held.isMoved && Math.abs(dx) + Math.abs(dy) < 2 / zoom) return;
    if (!held.isMoved) onBegin();
    held.isMoved = true;
    const [x, y] = snapped(held.x + dx, held.y + dy);
    onMove(held.kind, held.index, clamp(x, 0, level.w), clamp(y, 0, level.h));
  };
  const end = (): boolean => { const isMoved = !!drag.current?.isMoved; drag.current = null; return isMoved; };
  return { down, move, end };
}

// Painting a tile layer: a press prints, boxes or fills; a drag goes on printing or erasing; the
// cell under the pointer is kept for the ghost. `end` finishes a box and answers whether a stroke ended.
function useTilePainting({ level, zoom, paint, onBegin }: { level: Level; zoom: number; paint: Paint | null; onBegin: () => void }) {
  const [hover, setHover] = useState<[number, number] | null>(null);
  const stroke = useRef<Stroke | null>(null);
  const cellAt = (e: PointerEvent): [number, number] => {
    const box = (e.currentTarget as HTMLElement).getBoundingClientRect(); // the stage itself
    return [Math.floor((e.clientX - box.left) / zoom / level.tile), Math.floor((e.clientY - box.top) / zoom / level.tile)];
  };
  const touch = (tool: Paint, x: number, y: number): void => {
    if (tool.tool === "erase") tool.onEdit((map) => eraseAt(map, x, y));
    else if (tool.tool === "brush" && tool.stamp) { const stamp = tool.stamp; tool.onEdit((map, bounds) => stampAt(map, bounds, stamp, x, y)); }
  };
  const down = (tool: Paint) => (e: PointerEvent): void => {
    if (e.button !== 0) return;
    const [x, y] = cellAt(e);
    if (e.altKey) {
      const found = level.tiles[tool.index].cells.find((cell) => cell[0] === x && cell[1] === y);
      if (found) tool.onPick({ tx: found[2], ty: found[3], w: 1, h: 1 });
      return;
    }
    if (!tool.stamp && tool.tool !== "erase") return;
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId); // the stage itself
    onBegin();
    stroke.current = { tool: tool.tool, x, y, last: [x, y] };
    setHover([x, y]);
    const stamp = tool.stamp as Stamp; // only erase goes without one
    if (tool.tool === "fill") tool.onEdit((map, bounds) => fillFrom(map, bounds, stamp, x, y));
    else touch(tool, x, y);
  };
  const move = (tool: Paint) => (e: PointerEvent): void => {
    const [x, y] = cellAt(e);
    if (!hover || hover[0] !== x || hover[1] !== y) setHover([x, y]);
    const held = stroke.current;
    if (!held || (held.tool !== "brush" && held.tool !== "erase") || (held.last[0] === x && held.last[1] === y)) return;
    for (const [cx, cy] of cellsBetween(held.last[0], held.last[1], x, y)) touch(tool, cx, cy);
    held.last = [x, y];
  };
  const end = (): boolean => {
    const held = stroke.current;
    if (!held) return false;
    stroke.current = null;
    const stamp = paint?.stamp;
    if (held.tool === "box" && hover && paint && stamp) paint.onEdit((map, bounds) => boxOf(map, bounds, stamp, held.x, held.y, hover[0], hover[1]));
    return true;
  };
  return { hover, setHover, stroke, down, move, end };
}

type Ghost = { left: number; top: number; w: number; h: number };

// Where the next print lands: the box being drawn, or the stamp (one cell to erase) under the pointer.
function ghostOf(paint: Paint, hover: [number, number], stroke: Stroke | null): Ghost {
  if (stroke?.tool === "box") {
    return { left: Math.min(stroke.x, hover[0]), top: Math.min(stroke.y, hover[1]), w: Math.abs(hover[0] - stroke.x) + 1, h: Math.abs(hover[1] - stroke.y) + 1 };
  }
  const isOne = paint.tool === "erase" || !paint.stamp;
  return { left: hover[0], top: hover[1], w: isOne ? 1 : (paint.stamp as Stamp).w, h: isOne ? 1 : (paint.stamp as Stamp).h }; // isOne says there is a stamp
}

type ThingHandlers = { down: (kind: ThingKind, index: number, item: Point) => (e: PointerEvent) => void; menu: (kind: ThingKind, index: number) => (e: MouseEvent) => void };
type ThingsProps = { level: Level; hidden: Set<string>; slotOf: (id: string | null) => Slot | null; selection: Selection; ms: number; isAnimated: boolean; on: ThingHandlers };

const isPicked = (selection: Selection, kind: ThingKind, index: number): boolean => selection?.kind === kind && "index" in selection && selection.index === index;

// The props of one side of the characters.
function PropsOf({ level, hidden, selection, on, isFront }: Omit<ThingsProps, "slotOf" | "ms" | "isAnimated"> & { isFront: boolean }): JSX.Element | null {
  if (hidden.has("props")) return null;
  return <>{(level.props || []).map((prop, i) => !!prop.front === isFront && <PropView key={"p" + i} prop={prop}
    isSelected={isPicked(selection, "prop", i)} onDown={on.down("prop", i, prop)} onMenu={on.menu("prop", i)} />)}</>;
}

// The placed sprites, between the props behind and in front.
function SpritesOf({ level, hidden, slotOf, selection, ms, isAnimated, on }: ThingsProps): JSX.Element | null {
  if (hidden.has("sprites")) return null;
  return <>{level.sprites.map((sprite, i) => <SpriteView key={i} level={level} sprite={sprite}
    slot={slotOf(sprite.animation_id)} ms={isAnimated ? ms + i * 137 : 0}
    isSelected={isPicked(selection, "sprite", i)} onDown={on.down("sprite", i, sprite)} onMenu={on.menu("sprite", i)} />)}</>;
}

function MarkersOf({ level, hidden, selection, on }: Omit<ThingsProps, "slotOf" | "ms" | "isAnimated">): JSX.Element | null {
  if (hidden.has("markers")) return null;
  return <>{level.markers.map((marker, i) => <div key={i} class={"lv-marker" + (isPicked(selection, "marker", i) ? " on" : "")}
    style={`left:${marker.x}px;top:${marker.y}px`} onPointerDown={on.down("marker", i, marker)} onContextMenu={on.menu("marker", i)}
    title={`${marker.name} · ${marker.x}, ${marker.y}`}><span>{marker.name}</span></div>)}</>;
}

export type LevelCanvasProps = {
  level: Level; layers: Layer[]; hidden: Set<string>; slotOf: (id: string | null) => Slot | null; selection: Selection;
  onSelect: (selection: Selection) => void; onMove: (kind: ThingKind, index: number, x: number, y: number) => void; onDone: () => void;
  zoom: number; cameraX: number; hasGrid: boolean; isSnapped: boolean; isAnimated: boolean;
  tileImage: (layer: TileLayer) => string | null; paint: Paint | null; showSeams: boolean; onBegin: () => void;
  player: Player | null; onMenu: ((ask: CanvasMenuAsk) => void) | null;
  onHeld: (thing: HeldThing, point: Point) => void;
};

// What the world holds, back to front.
function World({ props, ms, ghost, on }: { props: LevelCanvasProps; ms: number; ghost: Ghost | null; on: ThingHandlers }): JSX.Element {
  const { level, layers, hidden, cameraX, player, paint } = props;
  const drawn = layers.filter((layer) => layer.drawn && !hidden.has(layer.id));
  const tile = level.tile;
  const things = { level, hidden, selection: props.selection, on };
  return (
    <>
      {drawn.filter((layer) => !layer.front).map((layer) => <LayerView key={layer.id} layer={layer} level={level} cameraX={cameraX} />)}
      <TileLayers level={level} hidden={hidden} tileImage={props.tileImage} showSeams={props.showSeams} paint={paint} />
      {props.hasGrid && <div class="lv-grid" style={`background-size:${tile}px ${tile}px`}></div>}
      {ghost && <div class={"lv-ghost" + (paint?.tool === "erase" ? " erase" : "")}
        style={`left:${ghost.left * tile}px;top:${ghost.top * tile}px;width:${ghost.w * tile}px;height:${ghost.h * tile}px`}></div>}
      <PropsOf {...things} isFront={false} />
      <SpritesOf {...things} slotOf={props.slotOf} ms={ms} isAnimated={props.isAnimated} />
      <PropsOf {...things} isFront={true} />
      {drawn.filter((layer) => layer.front).map((layer) => <LayerView key={layer.id} layer={layer} level={level} cameraX={cameraX} />)}
      <MarkersOf {...things} />
      {player && <PlayerView level={level} player={player} />}
      {!player && <div class="lv-camera" style={`left:${cameraX}px;width:${level.view_w}px;height:${Math.min(level.view_h, level.h)}px;top:${Math.max(0, level.h - level.view_h)}px`}></div>}
    </>
  );
}

// The stage's size and the world's transform: the whole level, or (playing) the camera's view.
function framing(level: Level, zoom: number, cameraX: number, isPlaying: boolean): { stage: string; world: string } {
  if (!isPlaying) return { stage: `width:${level.w * zoom}px;height:${level.h * zoom}px`, world: `transform:scale(${zoom})` };
  const top = Math.max(0, level.h - level.view_h);
  return { stage: `width:${level.view_w * zoom}px;height:${Math.min(level.view_h, level.h) * zoom}px`, world: `transform:scale(${zoom}) translate(${-cameraX}px, ${-top}px)` };
}

// `selection` is {kind: "sprite"|"prop"|"marker", index}; `onMove(kind, index, x, y)` while dragging,
// `onDone()` when let go (a drag or a paint stroke); `onBegin()` before a drag or a stroke changes
// anything. `tileImage(layer)` is a tile layer's tileset picture. With `player`, the stage takes no
// pointer. `onMenu` on a right click; `onHeld(thing, point)` when a thing dragged from the shelf is let go.
export function LevelCanvas(props: LevelCanvasProps): JSX.Element {
  const { level, zoom, player, paint, onMenu, onSelect } = props;
  const ms = useTicker(props.isAnimated);
  const drag = useThingDrag({ level, zoom, isSnapped: props.isSnapped, onSelect, onBegin: props.onBegin, onMove: props.onMove });
  const painting = useTilePainting({ level, zoom, paint, onBegin: props.onBegin });
  const pointOf = (e: MouseEvent): Point => {
    const box = stageOf(e).getBoundingClientRect();
    return { x: clamp(Math.round((e.clientX - box.left) / zoom), 0, level.w), y: clamp(Math.round((e.clientY - box.top) / zoom), 0, level.h) };
  };
  const drop = (e: DragEvent): void => {
    const held = heldIn(e);
    if (!held || player) return;
    e.preventDefault();
    props.onHeld(held, pointOf(e));
  };
  const menu = (kind: ThingKind | "level", index: number) => (e: MouseEvent): void => {
    e.preventDefault();
    e.stopPropagation();
    if (!onMenu || player) return;
    if (kind !== "level") onSelect({ kind, index });
    onMenu({ kind, index, point: pointOf(e), at: { x: e.clientX, y: e.clientY } });
  };
  const handleUp = (): void => { if (drag.end()) props.onDone(); if (painting.end()) props.onDone(); };
  const ghost = paint && painting.hover ? ghostOf(paint, painting.hover, painting.stroke.current) : null;
  const { stage, world } = framing(level, zoom, props.cameraX, !!player);
  return (
    <div class={"lv-stage" + (paint ? " painting" : "") + (player ? " playing" : "")} style={stage}
      onPointerDown={player ? undefined : paint ? painting.down(paint) : () => onSelect(null)}
      onPointerMove={player ? undefined : paint ? painting.move(paint) : drag.move}
      onPointerUp={handleUp} onPointerCancel={handleUp} onPointerLeave={() => paint && !painting.stroke.current && painting.setHover(null)}
      onDragOver={(e) => { if (!player && carriesHeld(e)) e.preventDefault(); }} onDrop={drop}
      onContextMenu={player ? undefined : menu("level", -1)}>
      <div class="lv-world" style={`width:${level.w}px;height:${level.h}px;${world}`}>
        <World props={props} ms={ms} ghost={ghost} on={{ down: drag.down, menu }} />
      </div>
    </div>
  );
}
