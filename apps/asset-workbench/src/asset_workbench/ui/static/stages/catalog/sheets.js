"use strict";

// A character's sheets: one card per anim type it requires (or has rows for), one line per
// direction, each showing the animation playing and what it points at: a sheet and which of its
// animations (`fox-run.png › idle`). Saving that animation on the sheet page links it by itself, or
// it is assigned by hand; a line with none offers "assign animation…", which opens the same dialog
// as a library tile. A slot from before sheets named animations shows its animation file.

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { EmptySlot } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import { Segmented } from "../../ui/components.js";
import { StatusTag, directionLabel, statusMeta } from "../../shared/catalog_status.js";
import { useAssign } from "../../shared/assign_dialog.js";
import { useLibrary } from "./portrait.js";
import * as api from "../../lib/api.js";
import { folderName } from "../../lib/format.js";

function FileLine({ slot, row, byId, show, onAssign }) {
  const direction = directionLabel(slot.direction) || "single direction";
  const anim = row?.anim_ref && row.anim_ok !== false ? byId.get(row.anim_ref) : null;
  const sheet = row?.sheet_ref && row.sheet_ok !== false ? byId.get(row.sheet_ref) : null;
  const pic = show === "sheet" ? sheet || anim : anim || sheet;
  if (!anim && !sheet) {
    const broken = (row?.anim_ref && row.anim_ok === false) || (row?.sheet_ref && row.sheet_ok === false);
    return html`<${EmptySlot} small className="cat-sheet-line" icon=${IconFilm}
      action=${html`<button type="button" class="btn tonal small" onClick=${() => onAssign(slot.direction)}>assign animation…</button>`}>${direction}
      · ${broken ? "its file is gone" : "no sheet yet"}<//>`;
  }
  const facts = [direction, row.frames && `${row.frames} frames`, row.fps && `${row.fps} fps`].filter(Boolean).join(" · ");
  const named = sheet && row.anim_name;
  const gone = named && row.anim_name_ok === false;
  return html`<div class="cat-sheet-line">
    <span class="cat-sheet-pic checker"><img class="px" src=${api.library.imageUrl(pic.id)} alt=${`${direction}, ${pic.kind}`} /></span>
    <span class="cat-sheet-facts">
      <span class="hint">${facts}</span>
      <span class="cat-sheet-files">${named
        ? html`<span class="cat-sheet-name">${folderName(sheet.file)}</span> <span class="cat-sheet-anim">› ${row.anim_name}</span>`
        : [sheet, anim].filter(Boolean).map((e) => folderName(e.file)).join(" · ")}</span>
      ${gone && html`<span class="badge warn">${row.anim_name} is gone from the sheet</span>`}
      ${!named && !anim && html`<span class="badge warn">no animation</span>`}${!sheet && html`<span class="badge">no sheet</span>`}
    </span>
    <button type="button" class="btn text small" onClick=${() => onAssign(slot.direction)}
      title="assign another animation to this direction">change</button>
  </div>`;
}

export function SheetsView({ data, matrix, character, act }) {
  const { byId } = useLibrary();
  const [show, setShow] = useState("play");
  const { dialog, assign } = useAssign(act);
  const row = matrix.rows.find((r) => r.character_id === character.id);
  const rows = new Map(data.animations.map((a) => [a.id, a]));
  const columns = matrix.anim_types.filter((a) => row && row.cells[a.id]);
  return html`<div class="cat-section cat-sheets">
    <div class="cat-row">
      <span class="hint grow">Each slot points at one animation of a sheet. Saving that animation on the sheet page links it by itself; or assign one by hand.</span>
      <${Segmented} label="show" value=${show} onChange=${setShow} options=${[["play", "play"], ["sheet", "sheet"]]} />
    </div>
    ${columns.length === 0
      ? html`<p class="hint">It requires no animation yet: give it a template under details, or assign one below.</p>`
      : html`<div class="cat-sheet-grid">${columns.map((a) => {
          const cell = row.cells[a.id];
          const meta = statusMeta(cell.status);
          return html`<div key=${a.id} class=${"cat-sheet-card " + meta.cls}>
            <div class="cat-row"><b class="grow">${a.name}</b><${StatusTag} status=${cell.status} /></div>
            ${cell.slots.map((slot) => html`<${FileLine} key=${slot.direction} slot=${slot} row=${rows.get(slot.animation_id)} byId=${byId} show=${show}
              onAssign=${(direction) => assign({ character, animTypeId: a.id, directions: [direction] })} />`)}
          </div>`;
        })}</div>`}
    <button type="button" class="cat-sheet-more" onClick=${() => assign({ character, animTypeId: "", directions: null })}>
      + assign to any anim type, one the template lacks too (it is added as an extra)</button>
    ${dialog}
  </div>`;
}
