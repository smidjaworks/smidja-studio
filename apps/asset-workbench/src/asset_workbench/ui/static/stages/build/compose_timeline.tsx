// Compose's timeline: one column per composed position, and a row each for the base's frame,
// how long it plays (held ones marked), the selected layer's frame, where it was moved, and
// whether it is in front or behind.

import type { JSX } from "preact";
import { useEffect, useRef } from "../../vendor/hooks.module.js";
import * as api from "./api.js";
import { label, nameOf, offsetOf } from "./compose_model.js";
import type { ComposeLayout, Layer, PlanRow, Side } from "./compose_model.js";
import { t } from "../../lib/i18n.js";

type TimelineProps = {
  layout: ComposeLayout; layer: Layer | null; position: number;
  ms: (position: number) => number; held: (position: number) => boolean;
  onSeek: (position: number) => void; onOrder: (position: number, z: Side) => void; v?: string | null;
};

// `ms(p)` is how long position p plays, `held(p)` whether that is a hold of the scene's own.
export function Timeline({ layout, layer, position, ms, held, onSeek, onOrder, v }: TimelineProps): JSX.Element {
  const gridRef = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    const now = gridRef.current && gridRef.current.querySelector(".tl-base.now");
    if (now) now.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [position]);

  const rows = layer ? layout.layers[layer.id] || [] : [];
  const positions = Array.from({ length: layout.length }, (_, p) => p);
  const columns = `grid-template-columns: repeat(${layout.length}, minmax(64px, 1fr))`;

  return (
    <div class="tl" ref={gridRef} role="group" aria-label={t("timeline")}>
      <div class="tl-row" style={columns}>
        {positions.map((p) => <button key={p} type="button"
          class={"tl-base tile" + (p === position ? " now" : "")}
          title={t("position {n} · frame {frame}", { n: p + 1, frame: layout.base[p] + 1 })} onClick={() => onSeek(p)}>
          <img loading="lazy" draggable={false} alt={t("frame {n}", { n: layout.base[p] + 1 })}
               src={api.compose.baseThumbUrl(layout.base[p], 96, v)} />
          <span class="tl-num">{layout.base[p] + 1}</span>
        </button>)}
      </div>
      <div class="tl-row tl-ms" style={columns}>
        {positions.map((p) => <button key={p} type="button" class={"tl-hold" + (held(p) ? " on" : "")}
          title={held(p) ? t("held: plays {ms} ms (h doubles it again, shift+h lets it go)", { ms: ms(p) }) : t("plays {ms} ms (h holds it twice as long)", { ms: ms(p) })}
          onClick={() => onSeek(p)}>{ms(p)} ms</button>)}
      </div>
      {layer && <LayerRows layer={layer} rows={rows} positions={positions} position={position} columns={columns}
        onSeek={onSeek} onOrder={onOrder} v={v} />}
    </div>
  );
}

type LayerRowsProps = {
  layer: Layer; rows: (PlanRow | null)[]; positions: number[]; position: number; columns: string;
  onSeek: (position: number) => void; onOrder: (position: number, z: Side) => void; v?: string | null;
};

// The selected layer's three rows: its frame, where it was moved, and its side of the base.
function LayerRows({ layer, rows, positions, position, columns, onSeek, onOrder, v }: LayerRowsProps): JSX.Element {
  return (
    <>
      <div class="tl-row" style={columns}>
        {positions.map((p) => <LayerFrameCell key={p} layer={layer} row={rows[p]} isNow={p === position} onSeek={() => onSeek(p)} v={v} />)}
      </div>
      <div class="tl-row tl-keys" style={columns}>
        {positions.map((p) => <KeyCell key={p} row={rows[p]} position={p} onSeek={() => onSeek(p)} />)}
      </div>
      <div class="tl-row" style={columns}>
        {positions.map((p) => {
          const row = rows[p];
          return <button key={p} type="button" disabled={!row}
            class={"tl-order " + (row ? row.z : "none")}
            title={t("in front of the base or behind it, on this frame")} onClick={() => onOrder(p, row!.z === "behind" ? "front" : "behind")}>
            {row ? row.z : ""}
          </button>; // the button is disabled where there is no row, so its click has one
        })}
      </div>
    </>
  );
}

type LayerFrameCellProps = { layer: Layer; row: PlanRow | null | undefined; isNow: boolean; onSeek: () => void; v?: string | null };

// The layer's frame at one position: its picture (or shadow), or "hidden".
function LayerFrameCell({ layer, row, isNow, onSeek, v }: LayerFrameCellProps): JSX.Element {
  return (
    <button type="button"
      class={"tl-layer tile" + (isNow ? " now" : "") + (row ? "" : " none")}
      title={row ? t("{name} frame {n}", { name: nameOf(layer), n: row.child }) : t("{name} is hidden here", { name: nameOf(layer) })}
      onClick={onSeek}>
      {row && row.shadow
        ? <><span class="cl-shadow" aria-hidden="true"></span><span class="tl-num">{Math.round(row.size[0])} px</span></>
        : row
        ? <><img loading="lazy" draggable={false} alt="" src={api.compose.layerUrl(layer.set, row.file, v)} />
            <span class="tl-num">s{row.child}</span></>
        : <span class="tl-num">{t("hidden")}</span>}
    </button>
  );
}

type KeyCellProps = { row: PlanRow | null | undefined; position: number; onSeek: () => void };

// Whether the layer was moved by hand at one position, and by how much.
function KeyCell({ row, position, onSeek }: KeyCellProps): JSX.Element {
  const isHere = !!row && row.keyed;
  return (
    <button type="button" class={"tl-key" + (isHere ? " on" : "")}
      aria-label={isHere ? t("position {n}: moved", { n: position + 1 }) : t("position {n}: follows the hand", { n: position + 1 })}
      title={row && row.missing ? t("no point on this frame of the base") : isHere ? t("moved by you; Del follows the hand again") : t("follows the hand")}
      onClick={onSeek}>
      <span class={"tl-diamond" + (isHere ? " on" : "") + (row && row.missing ? " warn" : "")}></span>
      <span class="tl-num">{isHere ? label(offsetOf(row)) : row && row.missing ? t("no point") : ""}</span>
    </button>
  );
}
