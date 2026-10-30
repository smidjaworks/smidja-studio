"use strict";

// The filmstrip under the workspace: one tile per frame in the folder,
// showing the edited pixels once the frame has been touched and the
// server's thumbnail until then, with a check to put it in the batch.
// Select all and clear lead the strip, so the batch is one click away
// whichever panel section is open. A right click on a tile is its menu (`onMenu`, menus.js).

import { html } from "../../../lib/html.js";
import * as api from "../api.js";
import { IconCheck, IconDiamond } from "../../../ui/icons.js";

// `held` is the store's map of loaded frames, read for thumbs and key marks.
// `sizes` is the size survey's frames ([{height, off}] by index) or null while it is measured.
// `painted` is the layer painted on ({ name, frames }: the indices held that have something on it),
// marked under each such tile.
export function Filmstrip({ frames, held, revision, active, checked, sizes = null, marks = null, painted = null, onSelect, onToggleChecked, onCheckAll, onClearChecked, onMenu = null }) {
  const all = frames.length > 0 && frames.every((f) => checked.has(f.index));
  return html`<div class="filmstrip">
    <div class="film-batch" role="group" aria-label="batch">
      <span class="film-count">${checked.size}/${frames.length} checked</span>
      <button type="button" class="btn tonal small" title="check every frame (ctrl+A)"
              disabled=${all} onClick=${onCheckAll}>select all</button>
      <button type="button" class="btn text small" disabled=${checked.size === 0}
              onClick=${onClearChecked}>clear</button>
    </div>
    ${frames.map((f) => {
      const loaded = held.get(f.index);
      const on = f.index === active;
      const isChecked = checked.has(f.index);
      const dim = checked.size > 0 && !isChecked && !on;
      return html`<div
        key=${f.index}
        class=${"film-tile" + (on ? " on" : "") + (dim ? " dim" : "") + (sizes && sizes[f.index] && sizes[f.index].off ? " off" : "")}
        title=${f.name}
        onClick=${() => onSelect(f.index)}
        onContextMenu=${onMenu && ((event) => { event.preventDefault(); onMenu(f.index, { x: event.clientX, y: event.clientY }); })}
      >
        <img src=${loaded && loaded.thumb ? loaded.thumb : api.edit.sourceUrl(f.index, 128, revision)}
             alt=${f.name} draggable="false" loading="lazy" />
        ${loaded && loaded.sourceOp && html`<span class="keyed-mark" title="keyed"><${IconCheck} size="xs" /></span>`}
        ${sizes && sizes[f.index] && sizes[f.index].height > 0 &&
          html`<span class="film-height" title="the character's height in this frame">${sizes[f.index].height}</span>`}
        ${marks && html`<span class=${"film-marks" + (marks.has(f.index) ? " on" : "")}
              title=${marks.has(f.index) ? "this frame carries anchors" : "no anchors on this frame"}><${IconDiamond} size="xs" filled=${marks.has(f.index)} /></span>`}
        <button
          class=${"tile-check" + (isChecked ? " on" : "")}
          title=${isChecked ? "uncheck" : "check for a batch"}
          aria-pressed=${isChecked}
          onClick=${(event) => {
            event.stopPropagation();
            onToggleChecked(f.index);
          }}
        >
          ${isChecked && html`<${IconCheck} size="xs" />`}
        </button>
        <span class="tile-num">${String(f.index + 1).padStart(3, "0")}</span>
        ${painted && painted.frames.has(f.index) &&
          html`<span class="film-painted" title=${`${painted.name} has pixels on this frame`}></span>`}
      </div>`;
    })}
  </div>`;
}
