"use strict";

// The pipeline stage: import ComfyUI presets and pick the one this project
// renders with. The chosen one wears its kind -- image, video, audio or text --
// and a card under it says what becomes of what it makes: every kind comes back
// into the project and the gallery, but only pictures become frames to build with.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { copyText } from "../lib/download.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { IconAlert, IconArrowRight, IconCheck, IconComfy, IconPlus } from "../ui/icons.js";
import { EmptyState } from "../ui/empty.js";
import { KindTag, PipelineIcon, kindOf, makesLine } from "../shared/pipeline_kind.js";
import { PipelineDialog } from "./pipeline_dialog.js";
import { plural } from "../lib/format.js";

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
    ["ok", "ComfyUI renders it", "a clip per prompt"],
    ["ok", "brought back", "into this project, each with its first frame as a thumbnail"],
    ["ok", "gallery", "plays in the viewer; keep the good ones, tag and compare them"],
    ["ok", "build", "build sprites on a clip extracts its frames, one clip at a time"],
  ],
  audio: [
    ["ok", "ComfyUI renders it", "a track per prompt"],
    ["ok", "brought back", "into this project, each with its waveform as a thumbnail"],
    ["ok", "gallery", "plays on its tile and in the viewer, beside its caption and lyrics"],
    ["off", "build", "sound has no frames to build from"],
  ],
  text: [
    ["ok", "reads a picture", "and answers in words"],
    ["ok", "describe and refine", "chosen in the describe dialog and the refine panel"],
    ["off", "not for rendering", "choose an image pipeline to render prompts"],
  ],
};

const ARTICLE = { image: "an", video: "a", audio: "an", text: "a" };

// What one render of the chosen pipeline is: what it takes, and the size, length and
// format its graph saves with, each naming the node it was read from. Only what the graph
// holds as a typed-in value is shown; a wired one is left out rather than guessed.
function Shape({ wf }) {
  const kind = kindOf(wf.type);
  const takes = wf.needs && wf.needs.length
    ? `a prompt + ${plural(wf.needs.length, "picture")}` : kind === "text" ? "a picture" : "a prompt";
  // A music graph says itself what it takes (a caption + lyrics).
  const own = (wf.shape || []).some((f) => f.label === "takes");
  const facts = [
    ...(own ? [] : [{ label: "takes", value: takes, source: wf.needs && wf.needs.length ? wf.needs.join(", ") : "" }]),
    ...(wf.shape || []),
  ];
  return html`<section class="shape" aria-label="what one render is">
    <span class=${"shape-icon k-" + kind}><${PipelineIcon} type=${kind} size=${28} /></span>
    <div class="shape-main">
      <div class="shape-title">${ARTICLE[kind]} ${kind} pipeline: ${makesLine(wf)}</div>
      <dl class="shape-facts">
        ${facts.map((f) => html`<div key=${f.label} class="shape-fact">
          <dt>${f.label}</dt>
          <dd>${f.value}</dd>
          ${f.source && html`<dd class="shape-source">${f.source}</dd>`}
        </div>`)}
      </dl>
    </div>
  </section>`;
}

function Outcome({ type }) {
  const steps = OUTCOME[kindOf(type)];
  return html`<section class="outcome" aria-label="what happens to what it makes">
    <div class="card-label">what happens to what it makes</div>
    <ol class="outcome-steps">
      ${steps.map(([state, title, detail]) => html`<li key=${title} class=${"outcome-step " + state}>
        <span class="outcome-title">
          ${state === "ok" && html`<${IconCheck} size="sm" />`}
          ${state === "warn" && html`<${IconAlert} size="sm" />`}
          ${title}
        </span>
        <span class="outcome-detail">${detail}</span>
      </li>`)}
    </ol>
  </section>`;
}

export function PipelineStage({ selected, onSelect, onContinue, comfyHost, onManage }) {
  const showBanner = useBanner();
  const [workflows, setWorkflows] = useState([]);
  const [choosing, setChoosing] = useState(false);

  const load = () =>
    api.generate.workflows().then((d) => setWorkflows(d.workflows)).catch((e) => showBanner.error(e));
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
      showBanner.done("opened ComfyUI");
      return;
    }
    if (await copyText(path)) {
      showBanner.done("opened ComfyUI — preset path copied; load it with Workflow › Open or by dragging the file in");
    } else {
      showBanner.done(`opened ComfyUI — load this preset: ${path}`);
    }
  };

  return html`
    <div class="stage">
      <div class="stage-head">
        <span class="stage-title">choose a pipeline</span>
        <span class="grow"></span>
        <div class="actions">
          <button type="button" class="btn tonal comfy" disabled=${!comfyHost} onClick=${openInComfy}
            title=${comfyHost
              ? "open ComfyUI and copy the selected preset's path"
              : "set the ComfyUI host in settings first"}>
            <${IconComfy} size="md" /> open in ComfyUI
          </button>
          <button class="btn tonal" onClick=${() => setChoosing(true)}>
            <${IconPlus} size="md" /> ${selected ? "change pipeline" : "choose pipeline"}
          </button>
          <button class="btn filled" disabled=${!selected} onClick=${onContinue}>
            continue to prompts <${IconArrowRight} size="md" />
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
                <span class="p-check"><${IconCheck} size="md" /></span>
              </div>
            </div>
            ${current && html`<${Shape} wf=${current} />`}
            ${current && html`<${Outcome} type=${current.type} />`}`
          : html`<${EmptyState} icon=${IconComfy} title="no pipeline chosen">Choose one of the imported pipelines; a
              ComfyUI workflow exported with "Save (API Format)" is imported in the game place's pipelines tab.<//>`}
      </div>

      ${choosing && html`<${PipelineDialog} current=${selected}
        onClose=${() => setChoosing(false)} onManage=${onManage && (() => { setChoosing(false); onManage(); })}
        onUse=${(ref) => { onSelect(ref); setChoosing(false); }} />`}
    </div>
  `;
}
