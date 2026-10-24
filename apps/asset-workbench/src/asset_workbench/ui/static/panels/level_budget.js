"use strict";

// Budget mode: what the level loads in memory (each background, tileset and sprite sheet at four
// bytes a pixel, a sheet shared by several sprites once), against the level's budget. The middle
// shows the total, a bar by kind and the biggest costs; the right column sets the budget and says
// where room can be saved (a sheet packed far bigger than the game draws it). The server measures
// (services/level_budget.py) each time the mode opens; the budget itself is the page's level's, so a
// change shows before it is saved.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { bytesText } from "../lib/format.js";
import * as api from "../lib/api.js";
import { NumberField } from "../ui/components.js";
import { Loading } from "../ui/empty.js";

const KINDS = [["sheet", "sprite sheets"], ["background", "backgrounds"], ["tileset", "tilesets"]];
const MB = 1024 * 1024;

export function useBudget(areaId, on, onError) {
  const [budget, setBudget] = useState(null);
  useEffect(() => {
    if (!on) return undefined;
    let current = true;
    api.levels.budget(areaId).then((answer) => current && setBudget(answer)).catch((e) => current && onError(e));
    return () => { current = false; };
  }, [areaId, on]);
  return on ? budget : null;
}

export function BudgetMain({ budget, budgetMb }) {
  if (!budget) return html`<div class="lv-budget"><${Loading} inline>measuring the level…<//></div>`;
  const limit = budgetMb * MB;
  const left = limit - budget.total;
  const scale = Math.max(limit, budget.total);
  const byKind = KINDS.map(([kind, label]) => [kind, label, budget.items.filter((i) => i.kind === kind).reduce((a, i) => a + i.bytes, 0)]);
  const top = budget.items[0]?.bytes || 1;
  return html`<div class="lv-budget">
    <div class="lv-budget-total">
      <b>${bytesText(budget.total)}</b>
      <span class="hint">of a ${budgetMb} MB budget for this level</span>
      <span class=${"chip " + (left >= 0 ? "ok" : "warn")}>${left >= 0 ? `fits · ${bytesText(left)} left` : `over by ${bytesText(-left)}`}</span>
    </div>
    <div class="lv-budget-bar" role="img" aria-label=${`${bytesText(budget.total)} of ${budgetMb} MB`}>
      ${byKind.map(([kind, label, bytes]) => bytes > 0 && html`<span key=${kind} class=${"k-" + kind} title=${`${label} ${bytesText(bytes)}`}
        style=${`width:${(bytes * 100) / scale}%`}></span>`)}
      ${budget.total > limit && html`<i class="lv-budget-limit" style=${`left:${(limit * 100) / scale}%`}></i>`}
    </div>
    <div class="lv-budget-legend">${byKind.map(([kind, label, bytes]) => html`<span key=${kind}><i class=${"k-" + kind}></i>${label} ${bytesText(bytes)}</span>`)}</div>
    <span class="cap">biggest costs</span>
    ${budget.items.length === 0
      ? html`<p class="hint">Nothing with a picture yet: link pictures to the backgrounds, and place sprites whose slots have sheets.</p>`
      : html`<table class="game-table lv-costs" aria-label="biggest costs">
          <thead><tr><th>what</th><th>size</th><th>memory</th><th></th></tr></thead>
          <tbody>${budget.items.map((item, i) => html`<tr key=${i}>
            <td><b>${item.name}</b> <span class="hint">${item.kind}${item.uses.length ? ` · ${item.uses.join(", ")}` : ""}</span></td>
            <td class="mono dim">${item.w} × ${item.h}</td>
            <td class="mono">${bytesText(item.bytes)}</td>
            <td class="lv-cost-bar"><span class=${"k-" + item.kind} style=${`width:${(item.bytes * 100) / top}%`}></span></td>
          </tr>`)}</tbody>
        </table>`}
  </div>`;
}

export function BudgetPanel({ budget, level, onChange }) {
  const tips = budget ? budget.items.filter((i) => i.smaller !== null && i.smaller !== undefined) : [];
  return html`<div class="lv-inspect">
    <div class="lv-inspect-head"><b>budget</b><span class="hint">what the game keeps in memory for this level</span></div>
    <${NumberField} label="budget" unit="MB" min=${1} max=${65536} value=${String(level.budget_mb)}
      onInput=${(e) => { const n = Number(e.currentTarget.value); if (e.currentTarget.value !== "" && n >= 1 && n <= 65536) onChange({ budget_mb: Math.round(n) }); }} />
    <p class="hint">A picture costs four bytes a pixel, as Godot keeps a 2D texture. A sheet several sprites play is loaded once.</p>
    <span class="cap">to save room</span>
    ${tips.length === 0
      ? html`<p class="hint">${budget ? "Every sheet is packed near the size the game draws it." : ""}</p>`
      : tips.map((item, i) => html`<div key=${i} class="lv-finding warn"><b>${item.name}</b>
          <span class="hint">${`Drawn ${item.drawn_h} px tall in the game from ${item.frame_h} px frames. Packed at twice game size it takes ` +
            `${bytesText(item.smaller)} instead of ${bytesText(item.bytes)}.`}</span></div>`)}
  </div>`;
}
