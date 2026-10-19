"use strict";

// The "source image" field of the generate step, for a workflow that starts from a
// picture. One image for every prompt, or a different one for each: the person
// switches between the two, and the choices of the other mode are kept so a
// switch back loses nothing. One per prompt is a filmstrip: a row per prompt, the
// gallery beside it, and a click on a gallery image lands on the selected row. Above the
// gallery, the selected row's picture with the prompt its clip was written from (the base).

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { PickCaption } from "../shared/pickdetail.js";
import * as api from "../lib/api.js";

function Thumb({ image, text }) {
  return html`<div class=${"source-thumb" + (image ? " has" : "")}>
    ${image ? html`<img src=${api.generate.thumbUrl(image.id, 128)} alt=${image.prompt} />` : text || "none"}
  </div>`;
}

// The selected row's picture, its prompt, and the base it was written from: the picture's own
// prompt, or the one edited on the prompts step. A picture chosen here instead of the one the
// prompt was written from is not what the clip was written from, so it says whose prompt it is.
function SourceDetail({ index, prompt, image, asWritten }) {
  const base = prompt.source && prompt.source.prompt;
  const own = asWritten || (!image && base);
  if (!image && !base) return null;
  return html`<section class="source-detail" aria-label="the selected prompt's picture">
    ${image && html`<img src=${api.generate.thumbUrl(image.id, 260)} alt=${image.prompt} />`}
    <div class="source-detail-text">
      <span class="source-detail-head">prompt ${String(index + 1).padStart(2, "0")}${prompt.label ? " · " + prompt.label : ""}</span>
      <p class="source-detail-prompt">${prompt.prompt}</p>
      <span class="source-detail-head">${own ? "written from" : "picture's prompt"}${own && image && base !== image.prompt
        ? html` <span class="source-detail-edited">· edited on the prompts step</span>` : ""}</span>
      <p class="source-detail-base" aria-label=${own ? "written from" : "picture's prompt"}>${own ? base : image.prompt}</p>
    </div>
  </section>`;
}

// The first prompt after `from` (wrapping round) that has no image yet.
function nextEmpty(many, count, from) {
  for (let step = 1; step <= count; step += 1) {
    const index = (from + step) % count;
    if (!many[index]) return index;
  }
  return from;
}

// `fromPrompts` is {prompt index: render id} when the prompts carry the picture each starts
// from; a row still on its own picture says "from prompt".
export function SourceField({ source, slot, prompts, images, imageOf, disabled, onMode, onChoose, onMany, fromPrompts }) {
  const each = slot.mode === "each";
  const [selected, setSelected] = useState(0);
  const at = Math.min(selected, Math.max(0, prompts.length - 1));
  const many = slot.many;

  const assign = (id) => {
    const next = { ...many, [at]: id };
    onMany(next);
    setSelected(nextEmpty(next, prompts.length, at));
  };
  const fillRest = () => {
    const id = many[at] || Object.values(many).filter(Boolean).pop();
    if (!id) return;
    onMany(Object.fromEntries(prompts.map((_, i) => [i, many[i] || id])));
  };
  const cycle = () => {
    if (!images.length) return;
    onMany(Object.fromEntries(prompts.map((_, i) => [i, images[i % images.length].id])));
  };

  const asWritten = (index) => !!fromPrompts && each && !!many[index] && fromPrompts[index] === many[index];
  const filled = fromPrompts ? prompts.filter((_, i) => asWritten(i)).length : 0;
  return html`<div class="source-field">
    <div class="source-head">
      <span class="source-label">${source.label}</span>
      ${filled > 0 && html`<span class="source-from" title="the pictures the clip prompts were written from">filled from prompts · ${filled} of ${prompts.length}</span>`}
      <div class="handoff-choices" role="group" aria-label=${source.label + ": which images"}>
        <button type="button" class=${"fchip" + (!each ? " on" : "")} aria-pressed=${!each}
          disabled=${disabled} onClick=${() => onMode("all")}>same for every prompt</button>
        <button type="button" class=${"fchip" + (each ? " on" : "")} aria-pressed=${each}
          disabled=${disabled} onClick=${() => onMode("each")}>one per prompt</button>
      </div>
    </div>
    ${!each
      ? html`<div class="source-row">
          <${Thumb} image=${imageOf(slot.one)} />
          <button class="btn tonal" disabled=${disabled} onClick=${() => onChoose()}>
            ${imageOf(slot.one) ? "change" : "choose from gallery"}</button>
          ${imageOf(slot.one) && html`<span class="source-own" title=${imageOf(slot.one).prompt}>
            <span class="source-detail-head">picture's prompt</span>
            <span class="source-own-text" aria-label="picture's prompt">${imageOf(slot.one).prompt}</span></span>`}
        </div>`
      : html`<div class="filmstrip">
          <ul class="source-list" aria-label="prompts">
            ${prompts.map((p, index) => {
              const image = imageOf(many[index]);
              const on = index === at;
              return html`<li key=${index}>
                <button type="button" class=${"source-row pick" + (on ? " on" : "")} aria-pressed=${on}
                  disabled=${disabled} onClick=${() => setSelected(index)}
                  aria-label=${`prompt ${index + 1}: ${p.label || p.prompt}, ${image ? "has an image" : "needs an image"}`}>
                  <span class="source-n">${String(index + 1).padStart(2, "0")}</span>
                  <${Thumb} image=${image} text=${on ? "…" : "none"} />
                  <span class="source-text" title=${p.prompt}>${p.label || p.prompt}</span>
                  <span class=${"source-state " + (image ? "ok" : "warn")}>${
                    image ? (asWritten(index) ? "from prompt" : "chosen") : on ? "choosing…" : "needs an image"}</span>
                </button>
              </li>`;
            })}
          </ul>
          <div class="filmstrip-side">
            ${prompts[at] && html`<${SourceDetail} index=${at} prompt=${prompts[at]} image=${imageOf(many[at])}
              asWritten=${asWritten(at)} />`}
            <div class="source-hint">click an image to put it on prompt ${at + 1}</div>
            ${images.length === 0
              ? html`<p class="hint">the gallery is empty; render something first</p>`
              : html`<div class="picker-grid">
                  ${images.map((img) => html`<button key=${img.id} type="button" class="picker-tile"
                    disabled=${disabled} title=${img.prompt} aria-label=${"use this image for prompt " + (at + 1)}
                    onClick=${() => assign(img.id)}>
                    <img src=${api.generate.thumbUrl(img.id, 160)} alt=${img.prompt} loading="lazy" />
                    <${PickCaption} img=${img} />
                  </button>`)}
                </div>`}
            <div class="source-tools">
              <button class="btn tonal small" disabled=${disabled} onClick=${fillRest}>fill the rest with this one</button>
              <button class="btn tonal small" disabled=${disabled || !images.length} onClick=${cycle}>cycle through the gallery</button>
              <button class="btn text small" disabled=${disabled} onClick=${() => onMany({})}>clear all</button>
            </div>
          </div>
        </div>`}
  </div>`;
}
