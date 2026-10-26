"use strict";

// What the page says about ComfyUI: a mark in the title bar with a dot that is green while it
// answers and red while it does not, and a warning line in every step that renders, shown only while it does not.
// Both read the one check (state/comfy.js), and both can ask again at once.

import { html } from "../lib/html.js";
import { MenuButton } from "../ui/components.js";
import { IconAlert, IconChevronDown, IconRefresh } from "../ui/icons.js";
import { useComfyHealth } from "../state/comfy.js";
import { t, tx } from "../lib/i18n.js";

// The title bar's mark: a dot and the name, quiet while ComfyUI answers and red ("offline") while
// it does not. It opens a menu that says where ComfyUI is and why it fails, and offers to check
// again or change the host, so the bar never grows a button when the state flips. `onSettings`
// opens the settings where the host is changed.
export function ComfyStatus({ onSettings }) {
  const { ok, host, version, error, checking, recheck } = useComfyHealth();
  const state = ok === null ? "unknown" : ok ? "up" : "down";
  const where = ok === null ? t("checking {host}…", { host: host || "ComfyUI" })
    : ok ? t("running at {host}", { host }) + (version ? ` · ${version}` : "")
    : error || t("not reachable at {host}", { host });
  const items = [
    { id: "check", label: checking ? t("checking…") : t("check again"), desc: where, disabled: checking },
    ...(onSettings ? [{ id: "host", label: t("change host…"), desc: t("in settings") }] : []),
  ];
  const mark = html`<span class="cdot"></span>
    <span class="comfy-status-label">ComfyUI</span>
    ${ok === false && html`<span class="comfy-status-off">${t("offline")}</span>
      <${IconChevronDown} size="sm" />`}`;
  return html`<${MenuButton} className=${"comfy-status " + state + (checking ? " checking" : "")}
    icon=${mark} title=${`ComfyUI ${where}`} items=${items}
    label=${ok === null ? t("ComfyUI: checking") : ok ? t("ComfyUI: running") : t("ComfyUI: not reachable")}
    onPick=${(id) => (id === "host" ? onSettings() : recheck())} />`;
}

// The warning a rendering step shows while ComfyUI does not answer; nothing otherwise.
export function ComfyOffline({ what = t("rendering") }) {
  const { ok, host, checking, recheck } = useComfyHealth();
  if (ok !== false) return null;
  return html`<div class="comfy-offline" role="alert">
    <${IconAlert} size="lg" />
    <span>${tx("ComfyUI is not reachable at {host}, so {what} will fail. Start it, or change the host in settings.",
      { host: html`<span class="mono">${host}</span>`, what })}</span>
    <span class="grow"></span>
    <button type="button" class="btn tonal small" disabled=${checking} onClick=${recheck}>
      <${IconRefresh} size="md" /> ${checking ? t("checking…") : t("check again")}</button>
  </div>`;
}
