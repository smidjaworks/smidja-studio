"use strict";

// The game place's disk tab (panels/game.js): what the open game takes on disk, by source (its folder, each footage folder), by set and by
// what holds the bytes (the set's frames, picks, cutouts, sheets and animations), and what a prune
// could free. Which rules decide that is the server's (services/prune.py); this page draws
// whatever rows come back.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { bytesText, plural } from "../lib/format.js";
import { useBanner } from "../ui/banner.js";
import { PruneSheet } from "../shared/prunesheet.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { EmptyState, Loading } from "../ui/empty.js";
import { IconDisk } from "../ui/icons.js";

const kindBytes = (set, ...kinds) => (set.kinds ? kinds.reduce((sum, k) => sum + set.kinds[k], 0) : null);
const cell = (n) => (n === null || n === 0 ? "–" : bytesText(n));
const sum = (list, by) => list.reduce((total, item) => total + by(item), 0);

// What a prune could free in a set, split by how the rules rate it: `ready` is what the sheet
// ticks for you, `way` what is only the way back to something.
function freeable(set) {
  const of = (test) => sum(set.prunable.filter(test), (p) => p.bytes);
  return { ready: of((p) => p.risk !== "way-back"), way: of((p) => p.risk === "way-back") };
}

function FreeCell({ ready, way }) {
  if (!ready && !way) return html`<span class="hint">none</span>`;
  return html`<span>
    ${ready > 0 && html`<span class="disk-free">${bytesText(ready)}</span>`}
    ${way > 0 && html`<span class="hint">${ready > 0 ? " + " : ""}${bytesText(way)} source, not ticked</span>`}
  </span>`;
}

export function DiskTab({ game, version, onChanged }) {
  const showBanner = useBanner();
  const [data, , load] = useAnswer(() => api.disk.overview(), [version], { onError: (e) => showBanner.error(e) });
  const [pruning, setPruning] = useState(null); // {project?} while the sheet is open

  const projects = data
    ? data.projects.map((p) => ({
        ...p,
        sets: [...p.sets].sort((a, b) => (b.bytes || 0) - (a.bytes || 0)),
        free: sum(p.sets, (s) => freeable(s).ready) + p.other,
      })).sort((a, b) => b.bytes - a.bytes)
    : [];
  const total = sum(projects, (p) => p.bytes);
  const free = sum(projects, (p) => p.free);

  const done = (answer) => {
    showBanner(answer.freed > 0
      ? `freed ${bytesText(answer.freed)} from ${plural(new Set(answer.pruned.map((p) => p.project)).size, "project")}`
      : "nothing to free");
    setPruning(null);
    load();
    onChanged();
  };

  return html`<div class="game-tab">
    <div class="game-tab-tools">
      <span class="hint">${data !== null && `${bytesText(total)} · ${plural(projects.length, "source")} · `}what ${game || "this game"} takes, and what can be made again</span>
      <span class="grow"></span>
      <button type="button" class="btn filled small" disabled=${data === null} onClick=${() => setPruning({})}>prune…</button>
    </div>
    <div>
      ${data === null
        ? html`<${Loading}>measuring the folders…<//>`
        : projects.length === 0
        ? html`<${EmptyState} icon=${IconDisk} title="nothing on disk yet">The game's frames, picks, cutouts and sheets
            show here with the room they take.<//>`
        : html`<table class="disk-table" aria-label="disk use by source and frame set">
            <thead><tr>
              <th scope="col">source / set</th><th scope="col" class="num">frames</th><th scope="col" class="num">picks</th>
              <th scope="col" class="num">cutouts</th><th scope="col" class="num">sheet</th><th scope="col" class="num">total</th>
              <th scope="col">can be made again</th>
            </tr></thead>
            <tbody>
              ${projects.map((p) => html`<${ProjectRows} key=${p.id} project=${p} onPrune=${() => setPruning({ project: p.path })} />`)}
            </tbody>
          </table>
          ${free > 0
            ? html`<p class="hint disk-note">Up to ${bytesText(free)} can be made again. Sets other sets were made from are listed,
                never ticked for you.</p>`
            : html`<${EmptyState} inline icon=${IconDisk} title="nothing to make again">Every folder here is a source; pruning
                would lose work.<//>`}`}
    </div>
    ${pruning && html`<${PruneSheet} project=${pruning.project} onClose=${() => setPruning(null)} onDone=${done} />`}
  </div>`;
}

function ProjectRows({ project, onPrune }) {
  return html`<tr class="disk-project">
      <th scope="row" colspan="5"><b>${project.label}</b> <span class="hint">${plural(project.sets.length, "set")}</span></th>
      <td class="num"><b>${bytesText(project.bytes)}</b></td>
      <td>${project.free > 0
        ? html`<button type="button" class="btn tonal small" onClick=${onPrune}>prune ${bytesText(project.free)}…</button>`
        : html`<span class="hint">none</span>`}</td>
    </tr>
    ${project.sets.map((s) => html`<tr key=${s.name} class="disk-set">
      <th scope="row"><span title=${s.from ? `made from ${s.from}` : s.name}>${s.name}</span> <span class="hint">${plural(s.count, "frame")}</span></th>
      <td class="num">${cell(kindBytes(s, "frames"))}</td>
      <td class="num">${cell(kindBytes(s, "picks"))}</td>
      <td class="num">${cell(kindBytes(s, "cutouts"))}</td>
      <td class="num">${cell(kindBytes(s, "sheets", "animations"))}</td>
      <td class="num">${s.external ? html`<span class="hint">a folder</span>` : bytesText(s.bytes)}</td>
      <td><${FreeCell} ...${freeable(s)} /></td>
    </tr>`)}
    ${project.other > 0 && html`<tr class="disk-set">
      <th scope="row"><span class="hint">caches the stages keep</span></th>
      <td class="num">–</td><td class="num">–</td><td class="num">–</td><td class="num">–</td>
      <td class="num">${bytesText(project.other)}</td>
      <td><${FreeCell} ready=${project.other} way=${0} /></td>
    </tr>`}`;
}
