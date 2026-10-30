"use strict";

// The layers strip, left of the picture next to the tool rail: what the tools paint on, beside
// what they paint with (canvas 2026-10-25, B2). One row per layer of the set's layout, top of the
// list drawn on top, the source locked at the bottom; the highlighted row is the one the tools
// paint on. Props only: the layout and the actions come from index.js (layering.js).

import { useEffect, useLayoutEffect, useRef, useState } from "../../../vendor/hooks.module.js";
import { html } from "../../../lib/html.js";
import { Slider, TextField } from "../components.js";
import { IconArrowDown, IconChevronLeft, IconChevronRight, IconEye, IconEyeOff, IconLock, IconMore, IconPlus } from "../../../ui/icons.js";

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
  const [naming, setNaming] = useState(null); // the id whose name is being typed
  const [draft, setDraft] = useState("");
  const [dragging, setDragging] = useState(null); // the index (bottom first) of the row held
  useEffect(() => {
    const slot = nameAsk && layout.layers.find((l) => l.id === nameAsk.id);
    if (!slot) return;
    if (!open) onOpen(true);
    setNaming(slot.id);
    setDraft(slot.name);
  }, [nameAsk]);
  if (!open) {
    return html`<div class="layers-strip folded">
      <button type="button" class="square-btn" title="layers" aria-label="show the layers" onClick=${() => onOpen(true)}><${IconChevronRight} size="md" /></button>
    </div>`;
  }
  const active = layout.layers.find((l) => l.id === layout.active) || null;
  const rows = layout.layers.map((slot, at) => ({ slot, at })).reverse();
  const startNaming = (slot) => {
    setNaming(slot.id);
    setDraft(slot.name);
  };
  const endNaming = (keep) => {
    if (keep && naming) acts.rename(naming, draft);
    setNaming(null);
  };
  return html`<div class="layers-strip" role="region" aria-label="layers">
    <div class="layers-head">
      <span>LAYERS</span>
      <button type="button" class="layers-icon" title="new paint layer (shift+N)" aria-label="new paint layer" onClick=${() => acts.add("pixels")}>
        <${IconPlus} size="md" />
      </button>
      <button type="button" class="layers-icon" title="fold the layers" aria-label="fold the layers" onClick=${() => onOpen(false)}><${IconChevronLeft} size="md" /></button>
    </div>
    <ul class="layers-list">
      ${rows.map(({ slot, at }) => {
        const layer = frame ? frame.layers.find((l) => l.id === slot.id) : null;
        const on = slot.id === layout.active;
        const painted = acts.paintedOn(slot.id);
        return html`<li key=${slot.id}
          class=${"layer-row" + (on ? " on" : "") + (slot.visible ? "" : " hidden") + (solo === slot.id ? " solo" : "") + (dragging === at ? " held" : "")}
          draggable=${naming ? "false" : "true"}
          onDragStart=${(event) => { setDragging(at); event.dataTransfer.effectAllowed = "move"; }}
          onDragOver=${(event) => dragging !== null && event.preventDefault()}
          onDrop=${(event) => { event.preventDefault(); if (dragging !== null) acts.move(dragging, at); setDragging(null); }}
          onDragEnd=${() => setDragging(null)}
          onContextMenu=${(event) => { event.preventDefault(); acts.onMenu(slot.id, { x: event.clientX, y: event.clientY }); }}>
          <button type="button" class="layer-pick" aria-pressed=${on} title=${`paint on ${slot.name}`}
                  onClick=${() => acts.choose(slot.id)} onDblClick=${() => startNaming(slot)}>
            ${layer ? html`<${LayerThumb} frame=${frame} layer=${layer} stamp=${stamp} />` : html`<span class="layer-thumb"></span>`}
            <span class="layer-text">
              ${naming === slot.id
                ? html`<${TextField} bare label="layer name" value=${draft} maxLength=${40} autoFocus className="layer-name-input"
                    onInput=${(e) => setDraft(e.currentTarget.value)} onEnter=${() => endNaming(true)}
                    onKeyDown=${(e) => e.key === "Escape" && endNaming(false)} onBlur=${() => endNaming(true)} />`
                : html`<span class="layer-name">${slot.name}</span>`}
              <span class="layer-kind">${slot.kind === "mask" ? "mask" : "pixels"}${slot.opacity < 1 ? ` · ${Math.round(slot.opacity * 100)}%` : ""}${painted ? ` · on ${painted}` : ""}</span>
            </span>
          </button>
          <button type="button" class=${"layers-icon eye" + (solo === slot.id ? " on" : "")}
                  aria-label=${`${slot.visible ? "hide" : "show"} ${slot.name}`}
                  title=${slot.visible ? "hide (alt+click: show only this)" : "show (alt+click: show only this)"}
                  onClick=${(event) => (event.altKey ? acts.onSolo(slot.id) : acts.toggle(slot.id))}>
            ${slot.visible ? html`<${IconEye} size="md" />` : html`<${IconEyeOff} size="md" />`}
          </button>
        </li>`;
      })}
      <li class="layer-row source">
        <span class="layer-pick">
          ${frame ? html`<${LayerThumb} frame=${frame} source stamp=${stamp} />` : html`<span class="layer-thumb"></span>`}
          <span class="layer-text">
            <span class="layer-name">source</span>
            <span class="layer-kind">${frame && frame.sourceOp ? "background removed" : "original"} · read-only</span>
          </span>
        </span>
        <span class="layers-icon" title="the source is changed by remove background or reset"><${IconLock} size="sm" /></span>
      </li>
    </ul>
    <div class="layers-foot">
      ${active && html`<${Slider} layout="row" label="opacity" min="0" max="100" unit="%" value=${Math.round(active.opacity * 100)}
        title=${`how opaque ${active.name} is, in every frame`}
        onInput=${(e) => acts.fade(active.id, Number(e.currentTarget.value) / 100)} />`}
      <div class="layers-buttons">
        <button type="button" class="btn tonal small" onClick=${() => acts.add("mask")}>+ mask</button>
        <button type="button" class="btn tonal small" disabled=${!active || !acts.canMerge(active.id)}
                title="lay this layer onto the one under it (ctrl+E)" onClick=${() => active && acts.mergeDown(active.id)}>merge <${IconArrowDown} size="sm" /></button>
        <button type="button" class="layers-icon" aria-label="more layer actions" title="more layer actions"
                onClick=${(event) => active && acts.onMenu(active.id, { x: event.clientX, y: event.clientY })}>
          <${IconMore} size="md" />
        </button>
      </div>
    </div>
  </div>`;
}
