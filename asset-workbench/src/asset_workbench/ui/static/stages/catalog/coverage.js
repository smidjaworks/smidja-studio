"use strict";

// The matrix: characters down the side, animations across the top. A cell is the lowest status
// among that animation's directions, with a square per direction under it; a row ends in how
// much of what it requires is approved. A click opens the cell's editor.

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { DirectionDots, STATUSES, StatusTag, statusMeta } from "../../shared/catalog_status.js";
import { IconPlus } from "../../ui/icons.js";
import { ExportCatalog } from "./gaps.js";

const ROLES = ["all", "player", "npc", "enemy", "boss", "other"];

export function CoverageTab({ data, matrix, open, onGo }) {
  const [role, setRole] = useState("all");
  const [mustOnly, setMustOnly] = useState(false);
  const [hideDone, setHideDone] = useState(false);
  const [exporting, setExporting] = useState(false);
  const characters = new Map(data.characters.map((c) => [c.id, c]));
  const columns = matrix.anim_types;
  const rows = matrix.rows.filter((row) => {
    const character = characters.get(row.character_id);
    if (role !== "all" && character.role !== role) return false;
    if (hideDone && row.total > 0 && row.done === row.total) return false;
    if (mustOnly && !Object.values(row.cells).some((cell) => cell.slots.some((s) => s.priority === "must" && s.status !== "approved"))) return false;
    return true;
  });

  if (data.characters.length === 0) {
    return html`<div class="cat-empty">
      <h2>No characters yet</h2>
      <p class="hint">Add the characters the game needs and what each should have. The matrix shows which
        animations exist and which an artist still owes you.</p>
      <button type="button" class="btn filled" onClick=${() => onGo("characters")}><${IconPlus} size=${14} /> add a character</button>
    </div>`;
  }

  return html`<div class="cat-page">
    <div class="cat-head">
      <h2>Coverage</h2>
      <span class="hint">which animations each character has, and which it lacks</span>
      <span class="grow"></span>
      <div class="cat-legend" aria-label="status key">${STATUSES.map((s) => html`<${StatusTag} key=${s.id} status=${s.id} />`)}</div>
    </div>
    <div class="cat-filters">
      <div class="fseg" role="group" aria-label="role">
        ${ROLES.map((name) => html`<button type="button" key=${name} class=${role === name ? "on" : ""}
          aria-pressed=${role === name} onClick=${() => setRole(name)}>${name}</button>`)}
      </div>
      <button type="button" class=${"fchip" + (mustOnly ? " on" : "")} aria-pressed=${mustOnly}
        onClick=${() => setMustOnly(!mustOnly)}>must only</button>
      <button type="button" class=${"fchip" + (hideDone ? " on" : "")} aria-pressed=${hideDone}
        onClick=${() => setHideDone(!hideDone)}>hide complete</button>
      <span class="grow"></span>
      <button type="button" class="btn tonal" onClick=${() => onGo("characters")}><${IconPlus} size=${14} /> character</button>
      <button type="button" class="btn filled" onClick=${() => setExporting(true)}>export hand-off</button>
    </div>
    ${columns.length === 0
      ? html`<p class="hint">No character has a template or any animation yet. Give one a template in Characters.</p>`
      : html`<div class="cat-matrix-wrap"><table class="cat-matrix">
          <thead><tr>
            <th class="cat-rowhead">character</th>
            ${columns.map((a) => html`<th key=${a.id} title=${a.category}>${a.name}</th>`)}
            <th class="cat-done">done</th>
          </tr></thead>
          <tbody>
            ${rows.map((row) => {
              const character = characters.get(row.character_id);
              return html`<tr key=${row.character_id} class=${character.variant_of ? "variant" : ""}>
                <th class="cat-rowhead" scope="row">
                  <b>${character.name}</b>
                  <span class="hint">${character.variant_of ? "variant · " : ""}${character.role} · ${character.directions === 1 ? "1 direction" : character.directions + " directions"}</span>
                </th>
                ${columns.map((a) => {
                  const cell = row.cells[a.id];
                  if (!cell) return html`<td key=${a.id}><${StatusTag} none=${true} /></td>`;
                  return html`<td key=${a.id}>
                    <button type="button" class="cat-cell" title=${`${character.name} · ${a.name}${cell.extra ? " (not required)" : ""}`}
                      aria-label=${`${character.name} ${a.name}: ${statusMeta(cell.status).label}, ${cell.done} of ${cell.total} approved`}
                      onClick=${() => open({ kind: "cell", ownerId: character.id, typeId: a.id })}>
                      <${StatusTag} status=${cell.status} full=${true} />
                      ${cell.slots.length > 1 && html`<${DirectionDots} slots=${cell.slots} />`}
                      ${cell.extra && html`<span class="hint">extra</span>`}
                    </button>
                  </td>`;
                })}
                <td class="cat-done"><span class="cat-pct"><span class="bar"><i style=${`width:${row.percent}%`}></i></span>
                  <span class="mono">${row.done} / ${row.total}</span></span></td>
              </tr>`;
            })}
          </tbody>
        </table></div>
        ${rows.length === 0 && html`<p class="hint">No character matches these filters.</p>`}
        <p class="hint cat-note">A cell is the lowest status among its directions, so one direction still missing keeps it
          missing. A row counts direction slots, not cells: a half-drawn walk cycle reads as half done.</p>`}
    ${exporting && html`<${ExportCatalog} data=${data} onClose=${() => setExporting(false)} />`}
  </div>`;
}
