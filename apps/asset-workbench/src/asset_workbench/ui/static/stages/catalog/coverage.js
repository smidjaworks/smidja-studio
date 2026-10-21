"use strict";

// The matrix: characters down the side, animations across the top. Every row is the same height and
// every cell the same size, with its direction squares always drawn, so a one-direction boss and an
// eight-direction player line up. A cell is the lowest status among that animation's directions; a row
// ends in a ring and how much of what it requires is approved. A click opens the cell's editor.

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { MenuButton, Segmented } from "../../ui/components.js";
import { Avatar, DirectionSquares, Ring, STATUSES, StagePips, StatusTag, stagesOf, statusMeta } from "../../shared/catalog_status.js";
import { IconChevronDown, IconPlus } from "../../ui/icons.js";
import { ExportCatalog } from "./gaps.js";
import { GameExport } from "./game_export.js";
import { linkThumb, useLibrary } from "./portrait.js";

const ROLES = ["all", "player", "npc", "enemy", "boss", "other"];

export function CoverageTab({ data, matrix, open, onGo }) {
  const { byId } = useLibrary();
  const [role, setRole] = useState("all");
  const [mustOnly, setMustOnly] = useState(false);
  const [hideDone, setHideDone] = useState(false);
  // "hand-off" (a list for an artist) or "game" (sheets for the engine) while its dialog is open.
  const [exporting, setExporting] = useState(null);
  const characters = new Map(data.characters.map((c) => [c.id, c]));
  // A slot as the matrix has it is the row without its stages: they come from the catalog read.
  const slotRows = new Map(data.animations.map((a) => [a.id, a]));
  const columns = matrix.anim_types;
  const rows = matrix.rows.filter((row) => {
    const character = characters.get(row.character_id);
    if (role !== "all" && character.role !== role) return false;
    if (hideDone && row.total > 0 && row.done === row.total) return false;
    if (mustOnly && !Object.values(row.cells).some((cell) => cell.slots.some((s) => s.priority === "must" && s.status !== "approved"))) return false;
    return true;
  });

  if (data.characters.length === 0) {
    return html`<div class="cat-page"><div class="cat-empty">
      <div class="cat-glyph"><${IconPlus} size=${20} /></div>
      <h2>No characters yet</h2>
      <p class="hint">Add the characters the game needs, say what each should have, and see which animations an
        artist still owes you.</p>
      <button type="button" class="btn filled" onClick=${() => onGo("characters")}>add a character</button>
    </div></div>`;
  }

  const grid = `grid-template-columns: 250px repeat(${columns.length}, minmax(0, 1fr)) 150px; min-width: ${250 + columns.length * 112 + 190}px`;

  return html`<div class="cat-page">
    <div class="cat-toolbar">
      <h2>Coverage</h2>
      <span class="hint">which animations each character has, and which it lacks</span>
      <span class="grow"></span>
      <${Segmented} label="role" value=${role} onChange=${setRole} options=${ROLES.map((name) => [name, name])} />
      <button type="button" class=${"fchip" + (mustOnly ? " on" : "")} aria-pressed=${mustOnly}
        onClick=${() => setMustOnly(!mustOnly)}>must only</button>
      <button type="button" class=${"fchip" + (hideDone ? " on" : "")} aria-pressed=${hideDone}
        onClick=${() => setHideDone(!hideDone)}>hide complete</button>
      <${MenuButton} className="cat-export-menu" label=${html`export <${IconChevronDown} size=${12} />`}
        title="hand the catalog on: a list for an artist, or the sheets for the game"
        items=${[
          { id: "hand-off", label: "hand-off markdown…", desc: "what is still to do, for an artist" },
          { id: "game", label: "game assets…", desc: "approved sheets, into the game's folder" },
        ]}
        onPick=${setExporting} />
    </div>
    ${columns.length === 0
      ? html`<p class="hint">No character has a template or any animation yet. Give one a template in Characters.</p>`
      : html`<div class="cat-mx-wrap"><div class="cat-mx" role="table" aria-label="coverage">
          <div class="cat-r head" role="row" style=${grid}>
            <span role="columnheader">character</span>
            ${columns.map((a) => html`<span key=${a.id} role="columnheader" title=${a.category}>${a.name}</span>`)}
            <span role="columnheader">done</span>
          </div>
          ${rows.map((row) => {
            const character = characters.get(row.character_id);
            return html`<div class=${"cat-r" + (character.variant_of ? " variant" : "")} role="row" key=${row.character_id} style=${grid}>
              <div class="cat-who" role="rowheader">
                <${Avatar} name=${character.name} src=${linkThumb(character.portrait, byId, 96)} />
                <div><b>${character.name}</b>
                  <small>${character.variant_of ? "variant" : character.role} · ${character.directions === 1 ? "1 direction" : character.directions + " directions"}</small></div>
              </div>
              ${columns.map((a) => {
                const cell = row.cells[a.id];
                if (!cell) return html`<div key=${a.id} class="cat-na" role="cell">-</div>`;
                const stages = stagesOf(cell.slots.map((slot) => slotRows.get(slot.animation_id) || slot));
                const must = cell.slots.some((s) => s.priority === "must" && s.status === "missing");
                return html`<div key=${a.id} role="cell"><button type="button"
                  class=${"cat-cell " + statusMeta(cell.status).cls + (must && cell.status === "missing" ? " must" : "") + (cell.extra ? " extra" : "")}
                  title=${`${character.name} · ${a.name}${cell.extra ? " (not required)" : ""}`}
                  aria-label=${`${character.name} ${a.name}: ${statusMeta(cell.status).label}, ${cell.done} of ${cell.total} approved${cell.extra ? ", not required" : ""}`}
                  onClick=${() => open({ kind: "cell", ownerId: character.id, typeId: a.id })}>
                  <${StatusTag} status=${cell.status} />
                  <span class="cat-cell-foot"><${DirectionSquares} slots=${cell.slots} />${cell.extra && html`<span class="hint">extra</span>`}
                    <${StagePips} stages=${stages} /></span>
                </button></div>`;
              })}
              <div class="cat-pct" role="cell"><${Ring} percent=${row.percent} /><span class="mono">${row.done} / ${row.total}</span></div>
            </div>`;
          })}
        </div></div>
        ${rows.length === 0 && html`<p class="hint">No character matches these filters.</p>`}
        <div class="cat-legend">
          ${STATUSES.map((s) => html`<${StatusTag} key=${s.id} status=${s.id} />`)}
          <span class="grow"></span>
          <span class="hint">a cell shows the lowest status among its directions; a square is one direction; the five marks are the stages of its linked frame set (frames, picked, cutout, sheet, animation)</span>
        </div>`}
    ${exporting === "hand-off" && html`<${ExportCatalog} data=${data} onClose=${() => setExporting(null)} />`}
    ${exporting === "game" && html`<${GameExport} onClose=${() => setExporting(null)} />`}
  </div>`;
}
