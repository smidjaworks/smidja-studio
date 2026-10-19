"use strict";

// What the page says about ComfyUI: a mark in the title bar with a dot that is green while it
// answers and red while it does not, and a warning line in every step that renders, shown only while it does not.
// Both read the one check (state/comfy.js), and both can ask again at once.

import { html } from "../lib/html.js";
import { MenuButton } from "../ui/components.js";
import { IconAlert, IconChevronDown, IconRefresh } from "../ui/icons.js";
import { useComfyHealth } from "../state/comfy.js";

// The title bar's mark: a dot and the name, quiet while ComfyUI answers and red ("offline") while
// it does not. It opens a menu that says where ComfyUI is and why it fails, and offers to check
// again or change the host, so the bar never grows a button when the state flips. `onSettings`
// opens the settings where the host is changed.
export function ComfyStatus({ onSettings }) {
  const { ok, host, version, error, checking, recheck } = useComfyHealth();
  const state = ok === null ? "unknown" : ok ? "up" : "down";
  const where = ok === null ? `checking ${host || "ComfyUI"}…`
    : ok ? `running at ${host}${version ? ` · ${version}` : ""}`
    : error || `not reachable at ${host}`;
  const items = [
    { id: "check", label: checking ? "checking…" : "check again", desc: where, disabled: checking },
    ...(onSettings ? [{ id: "host", label: "change host…", desc: "in settings" }] : []),
  ];
  const mark = html`<span class="cdot"></span>
    <span class="comfy-status-label">ComfyUI</span>
    ${ok === false && html`<span class="comfy-status-off">offline</span>
      <${IconChevronDown} size=${12} />`}`;
  return html`<${MenuButton} className=${"comfy-status " + state + (checking ? " checking" : "")}
    icon=${mark} title=${`ComfyUI ${where}`} items=${items}
    label=${ok === null ? "ComfyUI: checking" : ok ? "ComfyUI: running" : "ComfyUI: not reachable"}
    onPick=${(id) => (id === "host" ? onSettings() : recheck())} />`;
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
