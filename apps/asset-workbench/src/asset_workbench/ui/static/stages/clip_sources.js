"use strict";

// The prompts step follows the chosen pipeline. An image pipeline is written for in words, as
// it always was. A video pipeline that starts from a picture is written for from pictures: the
// person chooses renders, and each becomes one clip prompt written from the prompt that made
// it, keeping that render as the row's `source` so generate starts the clip from it. A video
// pipeline without a picture to start from takes words, written for a clip.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconImage, IconPlus, IconX } from "../ui/icons.js";
import { KINDS, PipelineIcon, isPicture, kindOf } from "../shared/pipeline_kind.js";
import * as api from "../lib/api.js";
import { Thumb, renderRef } from "../shared/thumb.js";

// The target model a kind of pipeline is written for, until the person picks another.
export const TARGET_FOR_KIND = { image: "qwen", video: "h3" };

// The chosen pipeline's preset (kind, and the source pictures it `needs`), looked up again when
// the choice changes. `fromPictures` is a video pipeline that starts from a picture.
export function usePipelineShape(pipeline) {
  const [preset, setPreset] = useState(null);
  useEffect(() => {
    if (!pipeline) { setPreset(null); return undefined; }
    let alive = true;
    api.generate.workflows()
      .then((d) => alive && setPreset(d.workflows.find((w) => w.ref === pipeline || w.name === pipeline) || null))
      .catch(() => alive && setPreset(null));
    return () => { alive = false; };
  }, [pipeline]);
  const kind = preset ? kindOf(preset.type) : null;
  const needsPicture = !!(preset && preset.needs && preset.needs.length);
  return { preset, kind, fromPictures: kind === "video" && needsPicture, needsPicture };
}

// What the pipeline makes, beside the step's title.
export function KindChip({ preset }) {
  if (!preset) return null;
  const kind = kindOf(preset.type);
  const what = preset.needs && preset.needs.length ? `a ${KINDS[kind].unit} from a picture` : KINDS[kind].makes;
  return html`<span class=${"kind-chip k-" + kind} title=${"the pipeline chosen for this project: " + preset.name}>
    <${PipelineIcon} type=${kind} size=${13} /><b>${kind}</b> · ${what}
    <span class="kind-chip-name">${preset.name.replace(/\.json$/, "")}</span></span>`;
}

// The pictures chosen to write clip prompts from, with what moves in them. Each picture's own
// prompt is the base its clip prompt is written from; `bases` holds the ones edited here
// ({render id: text}), and `onBase(id, text)` changes one (null puts the picture's own back).
export function ClipPanel({ images, chosen, note, onNote, onChoose, onRemove, disabled, bases = {}, onBase = () => {} }) {
  const [open, setOpen] = useState({});
  const byId = new Map(images.map((i) => [i.id, i]));
  const pictures = chosen.map((id) => byId.get(id)).filter(Boolean);
  return html`<section class="clip-panel" aria-label="source pictures">
    <div class="clip-head">
      <b>source pictures</b>
      <span class="hint">each becomes one clip prompt, written from the prompt that made it</span>
    </div>
    <div class="clip-row">
      <ul class="clip-strip" aria-label="chosen pictures">
        ${pictures.map((img, i) => html`<li key=${img.id} class=${"clip-pic" + (open[img.id] ? " open" : "")}>
          <${Thumb} item=${renderRef(img.id)} w=${200} alt=${img.prompt} />
          <span class="clip-n">${i + 1}</span>
          <button type="button" class="clip-drop" title="drop this picture" aria-label=${"drop picture " + (i + 1)}
            disabled=${disabled} onClick=${() => onRemove(img.id)}><${IconX} size=${11} /></button>
          <span class="clip-cap" title=${img.prompt}>${img.prompt || "no prompt; described first"}</span>
          <button type="button" class="btn text small" aria-expanded=${!!open[img.id]}
            onClick=${() => setOpen({ ...open, [img.id]: !open[img.id] })}>
            ${open[img.id] ? "hide base prompt" : bases[img.id] != null ? "base prompt · edited" : "base prompt"}</button>
          ${open[img.id] && html`<div class="clip-base">
            <textarea aria-label=${"base prompt for picture " + (i + 1)} disabled=${disabled}
              value=${bases[img.id] ?? img.prompt ?? ""}
              placeholder=${img.prompt ? "" : "no prompt; the picture is described first, or write what it shows"}
              onInput=${(e) => onBase(img.id, e.target.value === (img.prompt || "") ? null : e.target.value)}></textarea>
            <div class="clip-base-head">
              <span class="grow">${bases[img.id] != null
                ? html`<span class="clip-base-edited">edited</span> · the clip is written from this, the picture stays as it is`
                : "the clip prompt is written from this; edit it to drop what fits a still, or add what the clip should keep"}</span>
              ${bases[img.id] != null && html`<button type="button" class="btn text small" disabled=${disabled}
                onClick=${() => onBase(img.id, null)}>reset</button>`}
            </div>
          </div>`}
        </li>`)}
        <li><button type="button" class="clip-add" disabled=${disabled} onClick=${onChoose}>
          <${IconPlus} size=${16} /><span>${pictures.length ? "change pictures" : "choose from renders"}</span></button></li>
      </ul>
      <label class="field clip-note"><span>what moves <span class="hint">(optional, for every clip)</span></span>
        <textarea value=${note} disabled=${disabled} onInput=${(e) => onNote(e.target.value)}
          placeholder="she turns toward the camera, cloak sways in the wind; slow push-in; soft footsteps"></textarea></label>
    </div>
  </section>`;
}

// The picture a clip prompt starts from, on its row. `used` is false when the chosen pipeline
// does not start from a picture, so the row keeps it but says it is not used.
export function RowSource({ source, rows, used, pipelineName, disabled, onChange }) {
  const [gone, setGone] = useState(false);
  const [showBase, setShowBase] = useState(false);
  const from = rows.find((r) => !r.source && r.prompt === source.prompt);
  return html`<div class=${"row-source" + (used ? "" : " unused")}>
    ${gone
      ? html`<span class="row-source-gone">picture no longer held</span>`
      : html`<${Thumb} item=${renderRef(source.render_id)} w=${128} alt="the picture this clip starts from" lazy=${false}
          onError=${() => setGone(true)} />`}
    <span class="row-source-tag">${from ? `from ${from.label}'s picture` : "from a picture"}</span>
    ${!used && html`<span class="hint">not used by ${pipelineName || "this pipeline"}</span>`}
    ${used && html`<button type="button" class="btn text small" disabled=${disabled} onClick=${onChange}>
      <${IconImage} size=${12} /> change picture</button>`}
    ${source.prompt && html`<button type="button" class="btn text small" aria-expanded=${showBase}
      title="the text this clip prompt was written from" onClick=${() => setShowBase(!showBase)}>${showBase ? "hide base" : "base"}</button>`}
    ${showBase && html`<p class="row-source-base" aria-label="written from">${source.prompt}</p>`}
  </div>`;
}

// For "turn them into clip prompts": each kept prompt's picture, starred first, else the newest,
// in the order of the prompts.
export function picturesOf(rows, images) {
  const out = [];
  for (const row of rows) {
    if (row.culled || row.source) continue;
    const made = images.filter((i) => i.prompt === row.prompt && isPicture(i));
    const pick = made.filter((i) => i.starred).pop() || made[made.length - 1];
    if (pick && !out.includes(pick.id)) out.push(pick.id);
  }
  return out;
}
