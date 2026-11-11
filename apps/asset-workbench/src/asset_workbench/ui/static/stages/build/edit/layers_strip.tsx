// Edit's layers strip, left of the picture next to the tool rail: what the tools paint on, beside
// what they paint with (canvas 2026-10-25, B2). The strip is the build stages' shared one
// (../layers_strip.js); this gives it edit's rows: one per layer of the set's layout, top of the
// list drawn on top, the source fixed at the bottom; the highlighted row is the one the tools
// paint on. Props only: the layout and the actions come from index.tsx (layering.ts).

import type { ComponentType, JSX } from "preact";
import { useLayoutEffect, useRef } from "../../../vendor/hooks.module.js";
import { LayersStrip as BuildStrip } from "../layers_strip.js";
import { IconArrowDown } from "../../../ui/icons.js";
import { numberOf } from "./inputs.js";
import type { Layering } from "./layering.js";
import type { Frame, Layer, Layout, Point } from "./model/types.js";
import { t } from "../../../lib/i18n.js";

// The strip's actions: the layering's, the eye's alt+click and a row's menu.
export type LayerActs = Layering & { onSolo: (id: string) => void; onMenu: (id: string, at: Point) => void };

// ../layers_strip.js is plain JS: tsc reads its `opacity = null` default as that prop's only type.
const Strip = BuildStrip as unknown as ComponentType<Record<string, unknown>>;

type LayerThumbProps = { frame: Frame; layer?: Layer; source?: boolean; stamp: string };

// The layer's pixels as a picture: a mask white on black for what stays, pixels as they are.
function paintThumb(frame: Frame, layer: Layer | undefined, isSource: boolean, out: ImageData["data"]): void {
  if (isSource) out.set(frame.source);
  else if (layer && layer.kind === "mask") {
    for (let i = 0; i < layer.data.length; i++) {
      const alpha = layer.data[i];
      out[i * 4] = out[i * 4 + 1] = out[i * 4 + 2] = alpha;
      out[i * 4 + 3] = 255;
    }
  } else if (layer) out.set(layer.data);
}

// One layer of the frame on the canvas, small: a mask white on black for what stays, pixels as
// they are, the source as it is. Drawn again when `stamp` moves.
function LayerThumb({ frame, layer, source = false, stamp }: LayerThumbProps): JSX.Element {
  const ref = useRef<HTMLCanvasElement | null>(null);
  useLayoutEffect(() => {
    const canvas = ref.current;
    if (!canvas || !frame) return;
    canvas.width = frame.width;
    canvas.height = frame.height;
    const ctx = canvas.getContext("2d")!; // a canvas always gives a 2d context
    const image = ctx.createImageData(frame.width, frame.height);
    paintThumb(frame, layer, source, image.data);
    ctx.putImageData(image, 0, 0);
  }, [frame, layer, stamp]);
  return <canvas class="layer-thumb" ref={ref} aria-hidden="true"></canvas>;
}

type LayersStripProps = {
  layout: Layout;
  frame: Frame | null;
  solo: string | null;
  acts: LayerActs;
  stamp: string;
  open: boolean;
  onOpen: (open: boolean) => void;
  nameAsk?: { id: string; n: number } | null;
};

// The strip's rows, top first: every layer of the layout, then the source, fixed.
function rowsOf({ layout, frame, acts, stamp }: Pick<LayersStripProps, "layout" | "frame" | "acts" | "stamp">) {
  const rows: Record<string, unknown>[] = layout.layers.map((slot) => {
    const layer = frame ? frame.layers.find((l) => l.id === slot.id) : null;
    const painted = acts.paintedOn(slot.id);
    return {
      id: slot.id,
      name: slot.name,
      kind: [slot.kind === "mask" ? t("mask") : t("pixels"), slot.opacity < 1 && `${Math.round(slot.opacity * 100)}%`,
        painted && t("on {n}", { n: painted })].filter(Boolean).join(" · "),
      thumb: layer && frame && <LayerThumb frame={frame} layer={layer} stamp={stamp} />,
      visible: slot.visible,
      on: slot.id === layout.active,
      title: t("paint on {name}", { name: slot.name }),
    };
  }).reverse();
  rows.push({
    id: "source",
    name: t("source"),
    kind: `${frame && frame.sourceOp ? t("background removed") : t("original")} · ${t("read-only")}`,
    thumb: frame && <LayerThumb frame={frame} source stamp={stamp} />,
    fixed: true,
    fixedTitle: t("the source is changed by remove background or reset"),
    className: "source",
  });
  return rows;
}

// `layout` is the set's (model/layout.ts); `frame` the frame on the canvas, whose pixels the
// thumbnails show; `solo` the layer shown alone, or null; `acts` the strip's actions
// (layering.ts) plus `onSolo(id)` and `onMenu(id, at)`; `stamp` changes when anything was drawn;
// `nameAsk` ({ id, n }) opens a layer's name for typing (F2, the menu's rename).
export function LayersStrip({ layout, frame, solo, acts, stamp, open, onOpen, nameAsk = null }: LayersStripProps): JSX.Element {
  const active = layout.layers.find((l) => l.id === layout.active) || null;
  const count = layout.layers.length;
  // The strip counts from the top; the layout from the bottom.
  const bottomFirst = (at: number) => count - 1 - at;
  const opacity = active && {
    value: Math.round(active.opacity * 100),
    title: t("how opaque {name} is, in every frame", { name: active.name }),
    onInput: (e: Event) => acts.fade(active.id, numberOf(e) / 100),
  };
  const buttons = <>
    <button type="button" class="btn tonal small" onClick={() => acts.add("mask")}>{t("+ mask")}</button>
    <button type="button" class="btn tonal small" disabled={!active || !acts.canMerge(active.id)}
      title={t("lay this layer onto the one under it (ctrl+E)")} onClick={() => active && acts.mergeDown(active.id)}>{t("merge")} <IconArrowDown size="sm" /></button>
  </>;
  return <Strip rows={rowsOf({ layout, frame, acts, stamp })} solo={solo} open={open} onOpen={onOpen} nameAsk={nameAsk}
    addLabel={t("new paint layer")} addTitle={t("new paint layer (shift+N)")} onAdd={() => acts.add("pixels")}
    onPick={acts.choose} onRename={acts.rename} onToggle={acts.toggle} onSolo={acts.onSolo}
    onMove={(from: number, to: number) => acts.move(bottomFirst(from), bottomFirst(Math.min(to, count - 1)))}
    onMenu={acts.onMenu} onMore={acts.onMenu} opacity={opacity} buttons={buttons} />;
}
