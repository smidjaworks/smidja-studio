"use strict";

// The batch viewer: what one "rendered" row in the activity rail produced. The
// event carries the ids of its images; the images themselves are held in memory
// by the server, so after a restart the ids may no longer resolve and the
// dialog says so rather than showing an empty grid.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { IconX } from "../ui/icons.js";

export function BatchView({ event, onClose }) {
  const [images, setImages] = useState(null);

  useEffect(() => {
    const wanted = new Set(event.image_ids || []);
    api.generate
      .images()
      .then((d) => setImages(d.images.filter((img) => wanted.has(img.id))))
      .catch(() => setImages([]));
  }, [event]);

  const total = (event.image_ids || []).length;

  return html`<div class="dialog-scrim" onClick=${(e) => e.target === e.currentTarget && onClose()}>
    <div class="dialog">
      <div class="dialog-header">
        <span>rendered ${total} · ${event.workflow || ""}</span>
        <button class="icon-btn" title="close" aria-label="close" onClick=${onClose}>
          <${IconX} size=${15} />
        </button>
      </div>
      <div class="dialog-body">
        ${images === null
          ? html`<div class="muted">loading…</div>`
          : images.length === 0
          ? html`<div class="muted">these renders are no longer in memory — the images are held
              only while the workbench is running. Anything you kept is in the library.</div>`
          : html`<div class="gallery-grid">
              ${images.map(
                (img) => html`<a class="gallery-tile static" key=${img.id} href=${api.generate.imageUrl(img.id)}
                  target="_blank" rel="noopener" title=${img.prompt}>
                  <div class="thumb">
                    <img loading="lazy" src=${api.generate.thumbUrl(img.id, 320)} alt=${img.prompt} />
                  </div>
                  <div class="cap"><span class="name">seed ${img.seed}</span></div>
                </a>`
              )}
            </div>`}
      </div>
    </div>
  </div>`;
}
