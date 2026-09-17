"use strict";

// The filmstrip under the workspace: one tile per frame in the folder,
// showing the edited pixels once the frame has been touched and the
// server's thumbnail until then, with a check to put it in the batch.

import { html } from "../../html.js";
import * as api from "../../api.js";

// `held` is the store's map of loaded frames, read for thumbs and key marks.
export function Filmstrip({ frames, held, active, checked, onSelect, onToggleChecked }) {
  return html`<div class="filmstrip">
    ${frames.map((f) => {
      const loaded = held.get(f.index);
      const on = f.index === active;
      const isChecked = checked.has(f.index);
      const dim = checked.size > 0 && !isChecked && !on;
      return html`<div
        key=${f.index}
        class=${"film-tile" + (on ? " on" : "") + (dim ? " dim" : "")}
        title=${f.name}
        onClick=${() => onSelect(f.index)}
      >
        <img src=${loaded && loaded.thumb ? loaded.thumb : api.edit.sourceUrl(f.index, 128)}
             alt=${f.name} draggable="false" loading="lazy" />
        ${loaded && loaded.key && html`<span class="keyed-mark">✓</span>`}
        <button
          class=${"tile-check" + (isChecked ? " on" : "")}
          title=${isChecked ? "uncheck" : "check for a batch"}
          onClick=${(event) => {
            event.stopPropagation();
            onToggleChecked(f.index);
          }}
        >
          ${isChecked ? "✓" : ""}
        </button>
        <span class="tile-num">${String(f.index + 1).padStart(3, "0")}</span>
      </div>`;
    })}
  </div>`;
}
