// Compose's player: the base and its layers drawn where the server says they stand, and the
// selected layer dragged or turned on the frame in view. The server works out every position
// (compose.py); this only places pictures, so what is drawn is what a save will encode. `solo`
// (a layer's id, or BASE) draws that one alone and `baseHidden` leaves the base out, both only
// here; a locked layer is not dragged.

import type { JSX, RefObject } from "preact";
import { useRef, useState } from "../../vendor/hooks.module.js";
import { EmptySlot } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import * as api from "./api.js";
import { BASE, fitScale, offsetOf } from "./compose_model.js";
import type { ComposeBase, ComposeLayout, Layer, Offset, PlanRow } from "./compose_model.js";
import { t } from "../../lib/i18n.js";

const MAX_W = 640;
const MAX_H = 300;
// The browser's blend for each of compose's: what the server's `blended` reproduces.
const MIX: Record<string, string> = { add: "plus-lighter", multiply: "multiply" };

type Pointer = JSX.TargetedPointerEvent<HTMLDivElement>;
// Where the held layer stands while it is dragged or turned.
type Live = Offset & { id: string };
// A drag in progress: where it began, the placement it began from, the grip on the page, the angle.
type Grab = { at: number[]; start: Offset; centre: number[]; angle: number };

// How a layer is laid on what is under it, as style.
const lookOf = (row: PlanRow): string =>
  (row.opacity != null && row.opacity < 100 ? `opacity: ${row.opacity / 100};` : "") +
  (row.blend && MIX[row.blend] ? `mix-blend-mode: ${MIX[row.blend]};` : "");

type ShadowShapeProps = { row: PlanRow; scale: number };

// A shadow row: the ellipse the server draws, centred in its box and blurred as much.
export function ShadowShape({ row, scale }: ShadowShapeProps): JSX.Element {
  const { width, height, softness } = row.shadow!; // drawn only for a shadow's row
  const left = ((row.size[0] - width) / 2) * scale;
  const top = ((row.size[1] - height) / 2) * scale;
  return <span class="cp-shadow" style={`left: ${left}px; top: ${top}px; width: ${width * scale}px; height: ${height * scale}px;` +
    (softness ? `filter: blur(${softness * scale}px);` : "")}></span>;
}

type LayerImageProps = {
  set: string; row: PlanRow; scale: number; origin: number[]; selected: boolean; v?: string | null; order: number;
};

// One layer's picture: placed by where its frame's corner stands, turned about its grip.
function LayerImage({ set, row, scale, origin, selected, v, order }: LayerImageProps): JSX.Element {
  const [gx, gy] = row.grip;
  const style =
    `left: ${(row.x + origin[0]) * scale}px; top: ${(row.y + origin[1]) * scale}px;` +
    `width: ${row.size[0] * scale}px; height: ${row.size[1] * scale}px;` +
    `transform-origin: ${gx * scale}px ${gy * scale}px; transform: rotate(${row.rot}deg); z-index: ${order};` + lookOf(row);
  return (
    <div class={"cp-layer" + (selected ? " on" : "")} style={style}>
      {row.shadow
        ? <ShadowShape row={row} scale={scale} />
        : <img class="cp-img" draggable={false} alt="" src={api.compose.layerUrl(set, row.file, v)}
           style={row.flip ? "transform: scaleX(-1)" : ""} />}
    </div>
  );
}

type DragOptions = {
  boxRef: RefObject<HTMLDivElement | null>; current: Layer | undefined; currentRow: PlanRow | null | undefined;
  origin: number[]; scale: number; tool: string;
  onPlace: (id: string, change: { dx: number; dy: number }) => void; onTurn: (id: string, rot: number) => void;
};

// Where the turn of a grab stands: its angle about the grip, snapped to 15° with shift.
function turned(grab: Grab, event: Pointer): number {
  const now = Math.atan2(event.clientY - grab.centre[1], event.clientX - grab.centre[0]);
  const rot = grab.start.rot + ((now - grab.angle) * 180) / Math.PI;
  return Math.round(event.shiftKey ? Math.round(rot / 15) * 15 : rot);
}

// The selected layer held by the pointer: dragged with the move tool, turned with the turn tool,
// and placed (or turned) when it is let go.
function usePlayerDrag({ boxRef, current, currentRow, origin, scale, tool, onPlace, onTurn }: DragOptions) {
  const [live, setLive] = useState<Live | null>(null);
  const grabRef = useRef<Grab | null>(null);
  const down = (event: Pointer) => {
    if (!current || !currentRow || event.button !== 0) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    const rect = boxRef.current!.getBoundingClientRect(); // the box is drawn while the player is
    const start = offsetOf(currentRow);
    // The grip's place on the page, which a turn is measured about.
    const centre = [
      rect.left + (currentRow.hand[0] + start.dx + origin[0]) * scale,
      rect.top + (currentRow.hand[1] + start.dy + origin[1]) * scale,
    ];
    grabRef.current = { at: [event.clientX, event.clientY], start, centre,
      angle: Math.atan2(event.clientY - centre[1], event.clientX - centre[0]) };
    setLive({ id: current.id, ...start });
  };
  const move = (event: Pointer) => {
    const grab = grabRef.current;
    if (!grab || !current) return;
    if (tool === "turn") setLive({ id: current.id, ...grab.start, rot: turned(grab, event) });
    else {
      setLive({
        id: current.id, ...grab.start,
        dx: Math.round(grab.start.dx + (event.clientX - grab.at[0]) / scale),
        dy: Math.round(grab.start.dy + (event.clientY - grab.at[1]) / scale),
      });
    }
  };
  const up = () => {
    const grab = grabRef.current;
    grabRef.current = null;
    if (!grab || !live) return;
    setLive(null);
    if (live.dx !== grab.start.dx || live.dy !== grab.start.dy) onPlace(live.id, { dx: live.dx, dy: live.dy });
    if (live.rot !== grab.start.rot) onTurn(live.id, live.rot);
  };
  return { live, down, move, up };
}

// While the layer is held, it stands where the pointer has put it, not where the server last said.
function placed(layer: Layer, row: PlanRow | null, live: Live | null): PlanRow | null {
  if (!row || !live || live.id !== layer.id) return row;
  const x = row.hand[0] + live.dx - row.grip[0];
  const y = row.hand[1] + live.dy - row.grip[1];
  return { ...row, x, y, rot: live.rot };
}

type ComposePlayerProps = {
  layout: ComposeLayout | null; base: ComposeBase; layers: Layer[]; selected: string | null; position: number; tool: string;
  onPlace: (id: string, change: { dx: number; dy: number }) => void; onTurn: (id: string, rot: number) => void;
  showPoints: boolean; resample: string; v?: string | null; solo?: string | null; baseHidden?: boolean;
};

export function ComposePlayer(props: ComposePlayerProps): JSX.Element {
  if (!props.layout) return <EmptySlot className="stage-slot" icon={IconFilm}>{t("nothing to show yet")}</EmptySlot>;
  return <PlayerCanvas {...props} layout={props.layout} />;
}

type DrawnLayer = { layer: Layer; row: PlanRow };

function PlayerCanvas({
  layout, base, layers, selected, position, tool, onPlace, onTurn, showPoints, resample, v, solo = null, baseHidden = false,
}: ComposePlayerProps & { layout: ComposeLayout }): JSX.Element {
  const boxRef = useRef<HTMLDivElement | null>(null);
  const { size, origin } = layout.canvas;
  const scale = fitScale(size, MAX_W, MAX_H);
  const index = layout.base[position] ?? 0;
  const rowOf = (layer: Layer) => (layout.layers[layer.id] || [])[position] || null;
  const current = layers.find((layer) => layer.id === selected && !layer.lock);
  const currentRow = current && rowOf(current);
  const { live, down, move, up } = usePlayerDrag({ boxRef, current, currentRow, origin, scale, tool, onPlace, onTurn });

  const drawn = layers
    .filter((layer) => !solo || layer.id === solo)
    .flatMap((layer) => { const row = placed(layer, rowOf(layer), live); return row ? [{ layer, row }] : []; });
  const behind = drawn.filter(({ row }) => row.z === "behind");
  const front = drawn.filter(({ row }) => row.z !== "behind");
  const showBase = solo ? solo === BASE : !baseHidden;
  const hand = currentRow && showPoints ? currentRow.hand : null;
  const image = ({ layer, row }: DrawnLayer, order: number) => <LayerImage key={layer.id} set={layer.set} row={row}
    scale={scale} origin={origin} selected={layer.id === selected} v={v} order={order} />;
  return (
    <div class="checker frame cp-frame">
      <div class={"cp-box" + (current ? " grab" : "") + (tool === "turn" ? " turn" : "")} ref={boxRef}
           style={`width: ${size[0] * scale}px; height: ${size[1] * scale}px; image-rendering: ${resample === "nearest" ? "pixelated" : "auto"}`}
           onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}>
        {behind.map((item, i) => image(item, i))}
        {showBase && <img class="cp-img cp-base" draggable={false} alt={t("frame")}
             src={api.compose.baseUrl(index, v)}
             style={`left: ${origin[0] * scale}px; top: ${origin[1] * scale}px; width: ${base.sizes[index][0] * scale}px; z-index: ${behind.length}`} />}
        {front.map((item, i) => image(item, behind.length + 1 + i))}
        {hand && <span class="cp-point hand" title={t("the point it rides")}
          style={`left: ${(hand[0] + origin[0]) * scale}px; top: ${(hand[1] + origin[1]) * scale}px`}></span>}
      </div>
    </div>
  );
}
