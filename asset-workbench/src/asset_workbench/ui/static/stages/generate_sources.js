"use strict";

// The "source image" field of the generate step, for a workflow that starts from a
// picture. One image for every prompt, or a different one for each: the person
// switches between the two, and the choices of the other mode are kept so a
// switch back loses nothing.

import { html } from "../lib/html.js";
import * as api from "../lib/api.js";

function Thumb({ image }) {
  return html`<div class=${"source-thumb" + (image ? " has" : "")}>
    ${image ? html`<img src=${api.generate.thumbUrl(image.id, 128)} alt=${image.prompt} />` : "none"}
  </div>`;
}

export function SourceField({ source, slot, prompts, imageOf, disabled, onMode, onChoose }) {
  const each = slot.mode === "each";
  return html`<div class="source-field">
    <div class="source-head">
      <span class="source-label">${source.label}</span>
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
          <button class="btn tonal" disabled=${disabled} onClick=${() => onChoose(null)}>
            ${imageOf(slot.one) ? "change" : "choose from gallery"}</button>
        </div>`
      : html`<ul class="source-list">
          ${prompts.map((p, index) => {
            const image = imageOf(slot.many[index]);
            return html`<li class="source-row" key=${index}>
              <span class="source-n">${String(index + 1).padStart(2, "0")}</span>
              <${Thumb} image=${image} />
              <span class="source-text" title=${p.prompt}>${p.label || p.prompt}</span>
              <button class="btn tonal" disabled=${disabled} onClick=${() => onChoose(index)}
                aria-label=${(image ? "change" : "choose") + " the image for prompt " + (index + 1)}>
                ${image ? "change" : "choose"}</button>
            </li>`;
          })}
        </ul>`}
  </div>`;
}
