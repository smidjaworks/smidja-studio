"use strict";

// The pipeline stage: import ComfyUI presets and pick the one this project
// renders with. The chosen one wears its kind -- image, video, audio or text --
// and a card under it says what becomes of what it makes: this app brings back
// pictures only, so a video or audio pipeline renders into ComfyUI's output
// folder and stops there, and the card says so before the first render.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { IconAlert, IconArrowRight, IconCheck, IconComfy, IconPlus } from "../ui/icons.js";
import { KindTag, PipelineIcon, kindOf } from "../shared/pipeline_kind.js";
import { PipelineDialog } from "./pipeline_dialog.js";

// What becomes of what a pipeline makes, step by step: [state, title, detail]. `ok` is a
// step that happens, `warn` one that does not yet, `off` one that cannot follow from it.
const OUTCOME = {
  image: [
    ["ok", "ComfyUI renders it", "a picture per prompt"],
    ["ok", "brought back", "into this project, as each one finishes"],
    ["ok", "gallery", "keep the good ones, tag and compare them"],
    ["ok", "build", "kept pictures become frames to pick, edit, pack and animate"],
  ],
  video: [
    ["ok", "ComfyUI renders it", "a clip per prompt, into ComfyUI's output folder"],
    ["warn", "not brought back yet", "this app fetches pictures only, so the clips stay in ComfyUI's output folder"],
    ["off", "gallery", "no clips to show until they are brought back"],
    ["off", "build", "nothing to make frames from"],
  ],
  audio: [
    ["ok", "ComfyUI renders it", "a track per prompt, into ComfyUI's output folder"],
    ["warn", "not brought back yet", "this app fetches pictures only, so the tracks stay in ComfyUI's output folder"],
    ["off", "gallery", "no tracks to play until they are brought back"],
    ["off", "build", "sound has no frames to build from"],
  ],
  text: [
    ["ok", "reads a picture", "and answers in words"],
    ["ok", "describe and refine", "chosen in the describe dialog and the refine panel"],
    ["off", "not for rendering", "choose an image pipeline to render prompts"],
  ],
};

function Outcome({ type }) {
  const steps = OUTCOME[kindOf(type)];
  return html`<section class="outcome" aria-label="what happens to what it makes">
    <div class="card-label">what happens to what it makes</div>
    <ol class="outcome-steps">
      ${steps.map(([state, title, detail]) => html`<li key=${title} class=${"outcome-step " + state}>
        <span class="outcome-title">
          ${state === "ok" && html`<${IconCheck} size=${13} />`}
          ${state === "warn" && html`<${IconAlert} size=${13} />`}
          ${title}
        </span>
        <span class="outcome-detail">${detail}</span>
      </li>`)}
    </ol>
  </section>`;
}

export function PipelineStage({ selected, onSelect, onContinue, comfyHost, onChanged }) {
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
                <span class="p-type">${current ? current.scope : ""}</span>
                ${current && html`<${KindTag} type=${current.type} />`}
                <span class="p-check"><${IconCheck} size=${15} /></span>
              </div>
            </div>
            ${current && html`<${Outcome} type=${current.type} />`}`
          : html`<div class="muted">No pipeline chosen. Choose one of the imported presets, or import a
              ComfyUI workflow exported with "Save (API Format)".</div>`}
      </div>

      ${choosing && html`<${PipelineDialog} current=${selected} onChanged=${onChanged}
        onClose=${() => setChoosing(false)} onCleared=${() => onSelect(null)}
        onUse=${(ref) => { onSelect(ref); setChoosing(false); }} />`}
    </div>
  `;
}
