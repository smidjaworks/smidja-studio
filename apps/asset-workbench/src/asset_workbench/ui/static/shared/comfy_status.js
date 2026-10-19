"use strict";

// What the page says about ComfyUI: a mark in the title bar that is green while it answers and red
// while it does not, and a warning line in every step that renders, shown only while it does not.
// Both read the one check (state/comfy.js), and both can ask again at once.

import { html } from "../lib/html.js";
import { IconAlert, IconComfy, IconRefresh } from "../ui/icons.js";
import { useComfyHealth } from "../state/comfy.js";

// The title bar's mark. `onSettings` opens the settings where the host is changed.
export function ComfyStatus({ onSettings }) {
  const { ok, host, version, error, checking, recheck } = useComfyHealth();
  const state = ok === null ? "unknown" : ok ? "up" : "down";
  const title = ok === null ? "checking ComfyUI…"
    : ok ? `ComfyUI at ${host}${version ? ` · ${version}` : ""} — click to check again`
    : `${error || `ComfyUI not reachable at ${host}`} — click to check again`;
  return html`<span class="comfy-status-wrap">
    <button type="button" class=${"activity-btn comfy-status " + state} title=${title}
      aria-label=${ok === null ? "ComfyUI: checking" : ok ? "ComfyUI: running" : "ComfyUI: not reachable"}
      aria-busy=${checking} onClick=${recheck}>
      <${IconComfy} size=${15} />
      <span class="comfy-status-label">ComfyUI</span>
      <span class="cdot"></span>
    </button>
    ${ok === false && onSettings &&
    html`<button type="button" class="btn tonal small" onClick=${onSettings}>change host</button>`}
  </span>`;
}

// The warning a rendering step shows while ComfyUI does not answer; nothing otherwise.
export function ComfyOffline({ what = "rendering" }) {
  const { ok, host, checking, recheck } = useComfyHealth();
  if (ok !== false) return null;
  return html`<div class="comfy-offline" role="alert">
    <${IconAlert} size=${16} />
    <span>ComfyUI is not reachable at <span class="mono">${host}</span>, so ${what} will fail.
      Start it, or change the host in settings.</span>
    <span class="grow"></span>
    <button type="button" class="btn tonal small" disabled=${checking} onClick=${recheck}>
      <${IconRefresh} size=${14} /> ${checking ? "checking…" : "check again"}</button>
  </div>`;
}
