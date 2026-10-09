"use strict";

// The pipeline stage: import ComfyUI presets and pick the one this project
// renders with. Each preset wears an icon for its kind -- image, video or
// music -- inferred from the workflow's own output nodes on the server.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import {
  IconArrowRight,
  IconCheck,
  IconComfy,
  IconFilm,
  IconImage,
  IconText,
  IconMusic,
  IconPlus,
} from "../ui/icons.js";
import { PipelineDialog } from "./pipeline_dialog.js";

const PIPELINE_ICON = { image: IconImage, video: IconFilm, music: IconMusic, text: IconText };

export function PipelineIcon({ type, size = 16 }) {
  const Icon = PIPELINE_ICON[type] || IconImage;
  return html`<${Icon} size=${size} />`;
}

export function PipelineStage({ selected, onSelect, onContinue, comfyHost }) {
  const showBanner = useBanner();
  const [workflows, setWorkflows] = useState([]);
  const [choosing, setChoosing] = useState(false);

  const load = () =>
    api.generate.workflows().then((d) => setWorkflows(d.workflows)).catch((e) => showBanner(e, true));
  useEffect(() => { load(); }, [selected, choosing]);

  // With nothing chosen the dialog is the only thing to do, so open it.
  const [asked, setAsked] = useState(false);
  useEffect(() => {
    if (!selected && !asked) { setAsked(true); setChoosing(true); }
  }, [selected, asked]);

  const current = workflows.find((w) => w.ref === selected || w.name === selected) || null;

  // ComfyUI can't be told to preload a particular workflow from outside, so the
  // best we can do is open it (the same frontend ComfyUI Desktop serves) and put
  // the chosen preset's path on the clipboard, ready for its Workflow > Open.
  const openInComfy = async () => {
    if (!comfyHost) return;
    window.open(comfyHost, "_blank", "noopener");
    const path = current?.path;
    if (!path) {
      showBanner("opened ComfyUI");
      return;
    }
    try {
      await navigator.clipboard.writeText(path);
      showBanner("opened ComfyUI — preset path copied; load it with Workflow ▸ Open or by dragging the file in");
    } catch {
      showBanner(`opened ComfyUI — load this preset: ${path}`);
    }
  };

  return html`
    <div class="stage">
      <div class="stage-head">
        <span class="stage-title">choose a pipeline</span>
        <span class="grow"></span>
        <div class="actions">
          <button class="btn comfy" disabled=${!comfyHost} onClick=${openInComfy}
            title=${comfyHost
              ? "open ComfyUI and copy the selected preset's path"
              : "set the ComfyUI host in settings first"}>
            <${IconComfy} size=${15} /> open in ComfyUI
          </button>
          <button class="btn tonal" onClick=${() => setChoosing(true)}>
            <${IconPlus} size=${14} /> ${selected ? "change pipeline" : "choose pipeline"}
          </button>
          <button class="btn filled" disabled=${!selected} onClick=${onContinue}>
            continue to prompts <${IconArrowRight} size=${14} />
          </button>
        </div>
      </div>

      <div class="stage-body">
        ${selected
          ? html`<div class="preset-list">
              <div class="preset on static">
                <span class="p-icon"><${PipelineIcon} type=${current?.type} /></span>
                <span class="p-name">${current?.name || selected}</span>
                <span class="p-type">${current ? current.scope + " · " + current.type : ""}</span>
                <span class="p-check"><${IconCheck} size=${15} /></span>
              </div>
            </div>`
          : html`<div class="muted">No pipeline chosen. Choose one of the imported presets, or import a
              ComfyUI workflow exported with "Save (API Format)".</div>`}
      </div>

      ${choosing && html`<${PipelineDialog} current=${selected}
        onClose=${() => setChoosing(false)} onCleared=${() => onSelect(null)}
        onUse=${(ref) => { onSelect(ref); setChoosing(false); }} />`}
    </div>
  `;
}
