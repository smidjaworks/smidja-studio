"use strict";

// The zoom chip over edit's canvas and its compare view: zoom out, the zoom in percent, zoom in.

import { html } from "../../lib/html.js";
import { IconMinus, IconPlus } from "../../ui/icons.js";

// `onZoom(factor)` scales by 1.5 either way. `keys` names the edit page's - and + in the titles;
// `children` follow (fit, 1:1, the grid).
export function ZoomBox({ zoom, onZoom, keys = false, className = "", onPointerDown, children }) {
  return html`<span class=${"zoom-box" + (className ? " " + className : "")} onPointerDown=${onPointerDown}>
    <button type="button" class="zoom-step" title=${keys ? "zoom out (-)" : "zoom out"} aria-label="zoom out" onClick=${() => onZoom(1 / 1.5)}><${IconMinus} size="sm" /></button>
    <span class="zoom-label">${Math.round(zoom * 100)}%</span>
    <button type="button" class="zoom-step" title=${keys ? "zoom in (+)" : "zoom in"} aria-label="zoom in" onClick=${() => onZoom(1.5)}><${IconPlus} size="sm" /></button>
    ${children}
  </span>`;
}
