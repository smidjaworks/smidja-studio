"use strict";

// Edit's layers strip, left of the picture next to the tool rail: what the tools paint on, beside
// what they paint with (canvas 2026-10-25, B2). The strip is the build stages' shared one
// (../layers_strip.js); this gives it edit's rows: one per layer of the set's layout, top of the
// list drawn on top, the source fixed at the bottom; the highlighted row is the one the tools
// paint on. Props only: the layout and the actions come from index.js (layering.js).

import { useLayoutEffect, useRef } from "../../../vendor/hooks.module.js";
import { html } from "../../../lib/html.js";
import { LayersStrip as Strip } from "../layers_strip.js";
import { IconArrowDown } from "../../../ui/icons.js";

// One layer of the frame on the canvas, small: a mask white on black for what stays, pixels as
// they are, the source as it is. Drawn again when `stamp` moves.
function LayerThumb({ frame, layer, source = false, stamp }) {
  const ref = useRef(null);
  useLayoutEffect(() => {
    const canvas = ref.current;
    if (!canvas || !frame) return;
    canvas.width = frame.width;
    canvas.height = frame.height;
    const ctx = canvas.getContext("2d");
    const image = ctx.createImageData(frame.width, frame.height);
    const d = image.data;
    if (source) d.set(frame.source);
    else if (layer.kind === "mask") {
      for (let i = 0; i < layer.data.length; i++) {
        const v = layer.data[i];
        d[i * 4] = d[i * 4 + 1] = d[i * 4 + 2] = v;
        d[i * 4 + 3] = 255;
      }
    } else d.set(layer.data);
    ctx.putImageData(image, 0, 0);
  }, [frame, layer, stamp]);
  return html`<canvas class="layer-thumb" ref=${ref} aria-hidden="true"></canvas>`;
}

// `layout` is the set's (model/layout.js); `frame` the frame on the canvas, whose pixels the
// thumbnails show; `solo` the layer shown alone, or null; `acts` the strip's actions
// (layering.js) plus `onSolo(id)` and `onMenu(id, at)`; `stamp` changes when anything was drawn;
// `nameAsk` ({ id, n }) opens a layer's name for typing (F2, the menu's rename).
export function LayersStrip({ layout, frame, solo, acts, stamp, open, onOpen, nameAsk = null }) {
  const active = layout.layers.find((l) => l.id === layout.active) || null;
  const count = layout.layers.length;
  const rows = layout.layers.map((slot) => {
    const layer = frame ? frame.layers.find((l) => l.id === slot.id) : null;
    const painted = acts.paintedOn(slot.id);
    return {
      id: slot.id,
      name: slot.name,
      kind: `${slot.kind === "mask" ? "mask" : "pixels"}${slot.opacity < 1 ? ` · ${Math.round(slot.opacity * 100)}%` : ""}${painted ? ` · on ${painted}` : ""}`,
      thumb: layer && html`<${LayerThumb} frame=${frame} layer=${layer} stamp=${stamp} />`,
      visible: slot.visible,
      on: slot.id === layout.active,
      title: `paint on ${slot.name}`,
    };
  }).reverse();
  rows.push({
    id: "source",
    name: "source",
    kind: `${frame && frame.sourceOp ? "background removed" : "original"} · read-only`,
    thumb: frame && html`<${LayerThumb} frame=${frame} source stamp=${stamp} />`,
    fixed: true,
    fixedTitle: "the source is changed by remove background or reset",
    className: "source",
  });
  // The strip counts from the top; the layout from the bottom.
  const bottomFirst = (at) => count - 1 - at;
  return html`<${Strip} rows=${rows} solo=${solo} open=${open} onOpen=${onOpen} nameAsk=${nameAsk}
    addLabel="new paint layer" addTitle="new paint layer (shift+N)" onAdd=${() => acts.add("pixels")}
    onPick=${acts.choose} onRename=${acts.rename} onToggle=${acts.toggle} onSolo=${acts.onSolo}
    onMove=${(from, to) => acts.move(bottomFirst(from), bottomFirst(Math.min(to, count - 1)))}
    onMenu=${acts.onMenu} onMore=${acts.onMenu}
    opacity=${active && {
      value: Math.round(active.opacity * 100),
      title: `how opaque ${active.name} is, in every frame`,
      onInput: (e) => acts.fade(active.id, Number(e.currentTarget.value) / 100),
    }}
    buttons=${html`<button type="button" class="btn tonal small" onClick=${() => acts.add("mask")}>+ mask</button>
      <button type="button" class="btn tonal small" disabled=${!active || !acts.canMerge(active.id)}
              title="lay this layer onto the one under it (ctrl+E)" onClick=${() => active && acts.mergeDown(active.id)}>merge <${IconArrowDown} size="sm" /></button>`} />`;
}
