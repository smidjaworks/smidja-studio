"use strict";

// Choose one image from the project's gallery, for a workflow that starts from a
// picture. It only picks: the caller holds the choice and says what happens next.

import { useEffect } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconX } from "../ui/icons.js";
import { PickCaption, PickDetail, usePointed } from "./pickdetail.js";
import * as api from "../lib/api.js";

// Each picture shows the prompt it was made from, and the pane beside the grid the whole of it.
export function ImagePicker({ images, title, current, onPick, onClose }) {
  const pointed = usePointed(images);
  useEffect(() => {
    const onKey = (event) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return html`<div class="dialog-scrim" onClick=${(e) => e.target === e.currentTarget && onClose()}>
    <div class="dialog wide" role="dialog" aria-label=${title}>
      <div class="dialog-header">
        <span>${title}</span>
        <button class="icon-btn" title="close" aria-label="close" onClick=${onClose}><${IconX} size=${15} /></button>
      </div>
      <div class="dialog-body">
        ${images.length === 0
          ? html`<p class="hint">the gallery is empty; render something first, then come back</p>`
          : html`<div class="pick-split">
            <div class="picker-grid sp-grid">
              ${images.map((img) => html`<button key=${img.id} type="button"
                class=${"picker-tile sp-tile" + (img.id === current ? " on" : "")} aria-pressed=${img.id === current}
                title=${img.prompt} onClick=${() => onPick(img.id)} ...${pointed.handlers(img.id)}>
                <img src=${api.generate.thumbUrl(img.id, 200)} alt=${img.prompt} loading="lazy" />
                <${PickCaption} img=${img} />
              </button>`)}
            </div>
            <${PickDetail} img=${pointed.shown || images.find((i) => i.id === current) || null} />
          </div>`}
      </div>
    </div>
  </div>`;
}
