"use strict";

// The pieces every stage is built from, as preact components: the general controls (a copy
// of asset-workbench's, so the build pages look and behave as the rest of the app), one
// Slider for every range, the size bars and the lightbox.

import { html } from "../../lib/html.js";
import { useKeys } from "../../lib/keys.js";
import { IconMinus, IconPlus } from "../../ui/icons.js";

// ---- the knob row ----------------------------------------------------------

// The general controls are asset-workbench's (toggles.js, select.js and the rest are copies of
// the modules of its ui/ folder, compared by its tests/ui/test_copies.py); a stage imports them
// from here or from there.
export { Check, Segmented, Switch } from "../../ui/toggles.js";
export { Tabs } from "../../ui/tabs.js";
export { KeyHints } from "../../ui/key_hints.js";
export { Combo, ComboBox, Select, SelectBox } from "../../ui/select.js";
export { QueryInput } from "../../ui/query_input.js";
export { ContextMenu, MenuButton } from "../../ui/menus.js";
export { NumberField, TextField } from "../../ui/fields.js";
export { ColorBox } from "../../ui/color_box.js";

// A slider with its value, in one of the three rows it sits in: `knob` (pick's knob row),
// `option` (the edit options bar, the value in a chip) and `row` (a panel row: label, track,
// value). `onInput` gets the input event, as a native range's does.
export function Slider({ label, title, min, max, step, value, unit = "", onInput, layout = "knob" }) {
  const track = html`<input type="range" min=${min} max=${max} step=${step} value=${value} aria-label=${label} onInput=${onInput} />`;
  if (layout === "row") {
    return html`<label class="knob-row" title=${title}>
      <span class="row-label">${label}</span>${track}<b class="row-value">${value}${unit}</b>
    </label>`;
  }
  if (layout === "option") {
    return html`<label class="option" title=${title}>${label}${track}<${ValueChip}>${value}${unit}<//></label>`;
  }
  return html`<label class="knob" title=${title}>${label}${track}<span class="value">${value}${unit}</span></label>`;
}

// ---- the option strip ------------------------------------------------------

// Zoom out, the zoom in percent, zoom in; `onZoom(factor)` scales by 1.5 either way. `keys` names
// the edit page's - and + in the titles; `children` follow (fit, 1:1, the grid).
export function ZoomBox({ zoom, onZoom, keys = false, className = "", onPointerDown, children }) {
  return html`<span class=${"zoom-box" + (className ? " " + className : "")} onPointerDown=${onPointerDown}>
    <button type="button" class="zoom-step" title=${keys ? "zoom out (-)" : "zoom out"} aria-label="zoom out" onClick=${() => onZoom(1 / 1.5)}><${IconMinus} size="sm" /></button>
    <span class="zoom-label">${Math.round(zoom * 100)}%</span>
    <button type="button" class="zoom-step" title=${keys ? "zoom in (+)" : "zoom in"} aria-label="zoom in" onClick=${() => onZoom(1.5)}><${IconPlus} size="sm" /></button>
    ${children}
  </span>`;
}

export function ValueChip({ children }) {
  return html`<span class="value-chip">${children}</span>`;
}

// ---- sizes -----------------------------------------------------------------

// One bar per frame, as tall as the character in it, against the set's median
// (dashed) and the band a frame may drift in. A frame past the band is amber;
// `active` outlines one. `heights` is the survey's frames: [{height, off}].
export function HeightBars({ frames, median, flag, active, onPick, height = 64, label = "character height of each frame against the set median" }) {
  const W = 267;
  const H = height;
  const floor = H - 3.5;
  const top = 4;
  const most = Math.max(median, ...frames.map((f) => f.height), 1);
  const scale = (floor - top) / most;
  const slot = W / Math.max(frames.length, 1);
  const bar = Math.min(30, slot * 0.7);
  const y = (height) => floor - height * scale;
  const band = (median * flag) / 100;
  return html`<svg class="height-bars" width="100%" viewBox=${`0 0 ${W} ${H}`} role="img" aria-label=${label}>
    <rect x="0" y=${y(median + band)} width=${W} height=${2 * band * scale} class="hb-band" />
    <line x1="0" y1=${y(median)} x2=${W} y2=${y(median)} class="hb-median" />
    <line x1="0" y1=${floor} x2=${W} y2=${floor} class="hb-floor" />
    ${frames.map((f, i) => {
      const x = i * slot + (slot - bar) / 2;
      return html`<g key=${i} class=${"hb-bar" + (f.off ? " off" : "") + (onPick ? " pick" : "")}
                     onClick=${onPick ? () => onPick(i) : undefined}>
        <title>${`frame ${i + 1} · ${f.height} px`}</title>
        <rect x=${x} y=${y(f.height)} width=${bar} height=${Math.max(f.height * scale, 0)} />
        <rect x=${i * slot} y="0" width=${slot} height=${H} class="hb-hit" />
        ${i === active && html`<rect x=${x - 1.5} y=${y(f.height) - 1.5} width=${bar + 3} height=${f.height * scale + 3} class="hb-active" />`}
      </g>`;
    })}
  </svg>`;
}

// ---- overlays --------------------------------------------------------------

// A modal key layer (keys.js) while it shows a frame: the page under it hears nothing.
export function Lightbox({ src, caption, step, onToggle, onClose }) {
  useKeys((event, key) => {
    if (key === "arrowleft") step(-1);
    else if (key === "arrowright") step(1);
    else if (key === "escape") onClose();
    // Only the stages that own a selection pass onToggle; space picks
    // the frame being looked at without closing the lightbox.
    else if (onToggle && key === " ") {
      event.preventDefault();
      onToggle();
    } else return false;
    return true;
  }, { modal: true, active: src != null });

  if (src == null) return null;
  return html`<div
    class="lightbox"
    onClick=${(event) => {
      if (event.target === event.currentTarget) onClose();
    }}
  >
    <img src=${src} alt="" />
    <div class="cap">${caption}</div>
  </div>`;
}
