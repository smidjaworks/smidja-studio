"use strict";

// The gallery tab of compose's source drawer: the project's renders and the library's pictures,
// several to pick, in the order they are picked. Compose is sprite-workbench's page and knows
// nothing of the gallery, so the host passes this in; each pick is {key, label, src} and compose
// uploads src, which keeps the layer when the gallery is cleared.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { Segmented } from "../../ui/components.js";
import { isPicture } from "../../shared/pipeline_kind.js";
import * as api from "../../lib/api.js";
import { Thumb, libraryRef, renderRef } from "../../shared/thumb.js";

const labelOf = (item) => (item.prompt || item.name || item.id || "picture").slice(0, 24);

export function ComposeGallery({ picked, onToggle }) {
  const [from, setFrom] = useState("renders");
  const [renders, setRenders] = useState(null);
  const [library, setLibrary] = useState(null);

  useEffect(() => {
    api.generate.images().then((d) => setRenders(d.images.filter(isPicture))).catch(() => setRenders([]));
    api.library.list()
      .then((d) => setLibrary(d.entries.filter((e) => e.exists !== false && e.kind !== "animation" && isPicture(e))))
      .catch(() => setLibrary([]));
  }, []);

  const items = (from === "renders" ? renders : library) || [];
  const full = from === "renders" ? api.generate.imageUrl : api.library.imageUrl;
  const order = [...picked];

  return html`<div class="cg">
    <${Segmented} label="where the pictures are" value=${from} onChange=${setFrom}
      options=${[["renders", `renders${renders ? ` ${renders.length}` : ""}`], ["library", `library${library ? ` ${library.length}` : ""}`]]} />
    ${renders && library && items.length === 0
      ? html`<p class="hint">nothing here yet</p>`
      : html`<div class="picker-grid cg-grid">
        ${items.map((item) => {
          const key = `${from}:${item.id}`;
          const at = order.indexOf(key);
          return html`<button key=${key} type="button" class=${"picker-tile" + (at >= 0 ? " on" : "")}
            aria-pressed=${at >= 0} title=${item.prompt || item.name || ""}
            onClick=${() => onToggle({ key, label: labelOf(item), src: full(item.id) })}>
            <${Thumb} item=${from === "renders" ? renderRef(item.id) : libraryRef(item.id)} w=${120} alt=${item.prompt || ""} />
            ${at >= 0 && html`<span class="cg-n">${at + 1}</span>`}
          </button>`;
        })}
      </div>`}
  </div>`;
}
