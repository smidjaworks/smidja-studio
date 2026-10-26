"use strict";

// Export a level to Godot: the game's folder (the one holding project.godot; the catalog's game
// export's folder until this level has its own), the live link, and every file the write would
// touch, each new, an update, unchanged, or changed in Godot since the workbench wrote it. A changed
// file stops the write until the user says keep Godot's or replace. What the level holds that does
// not go (a sprite whose slot is not approved, a layer without a picture) is listed under it. The
// server plans and writes (exports/level.py).

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { bytesText, plural } from "../lib/format.js";
import { pref } from "../lib/prefs.js";
import * as api from "../lib/api.js";
import { useAction } from "../ui/action.js";
import { Segmented, Switch } from "../ui/components.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { EmptyState, Loading } from "../ui/empty.js";
import { conflictChoices } from "../shared/exportdialog.js";
import { FolderField, useFolder } from "../shared/folder_browser.js";
import { errorText } from "../lib/i18n.js";

const STATES = { new: ["new", "info"], update: ["update", "info"], unchanged: ["unchanged", ""], changed: ["changed in Godot", "warn"] };
const CONFLICTS = conflictChoices("Godot's");

// The folder a level is exported to: its own, else the one the catalog's game export last used.
export const exportFolder = (level) => level.export.folder || pref("export.game", null)?.folder || "";

export function LevelExportDialog({ areaId, level, onExport, onClose }) {
  const [folder, setFolder] = useState(() => exportFolder(level));
  const where = useFolder("folder", { value: folder, onChange: setFolder });
  const [plan, setPlan] = useState(null);
  const [problem, setProblem] = useState("");
  const [conflicts, setConflicts] = useState("keep");
  const { busy, run } = useAction();
  const live = level.export.live;

  useEffect(() => {
    let current = true;
    const timer = setTimeout(() => {
      if (!folder.trim()) { setPlan(null); setProblem("choose the game's folder: the one holding project.godot"); return; }
      api.levels.exportPlan({ area_id: areaId, folder: folder.trim() })
        .then((answer) => { if (current) { setPlan(answer); setProblem(""); } })
        .catch((e) => { if (current) { setPlan(null); setProblem(errorText(e)); } });
    }, plan ? 350 : 0);
    return () => { current = false; clearTimeout(timer); };
  }, [folder, areaId]);

  const changed = plan ? plan.counts.changed : 0;
  const writes = plan ? plan.counts.new + plan.counts.update + (conflicts === "replace" ? changed : 0) : 0;
  const go = () => run(() => api.levels.export({ area_id: areaId, folder: folder.trim(), conflicts }), {
    say: (answer) => `wrote ${plural(answer.written.length, "file")} to ${answer.folder}`,
    onDone: () => { onExport({ folder: plan.folder, live }); onClose(); },
  });
  const setLive = (on) => run(() => api.levels.save({ area_id: areaId, export: { folder: plan ? plan.folder : level.export.folder, live: on } }), {
    say: (saved) => (on ? `live: every save of this level is written into ${saved.export.folder}` : "the live link is off"),
    onDone: (saved) => onExport(saved.export),
  });

  return html`<${Dialog} wide label="export to Godot" locked=${busy} onClose=${onClose} className="game-export">
    <${DialogHeader} disabled=${busy} onClose=${onClose}
      title=${html`export to Godot <span class="hint">the level as a scene, with what it uses, written into the game's folder</span>`} />
    <div class="dialog-body game-body">
      <div class="game-side">
        <${FolderField} folder=${where} label="game folder"
          hint="A Godot 4.3 or newer project: the folder holding project.godot." />
        ${problem ? html`<p class="hint warn">${problem}</p>` : plan && html`<p class="hint">the scene: <span class="mono">${plan.scene}</span></p>`}
        <span class="cap">live link</span>
        ${plan || live
          ? html`<${Switch} label="write every save into the game" checked=${live} onChange=${(e) => setLive(e.currentTarget.checked)} />`
          : html`<p class="hint">Choose a Godot game first.</p>`}
        <p class="hint">With the link on, each save of this level is written straight into the game and Godot reloads it.
          A file changed in Godot since it was written is never written over.</p>
      </div>
      <div class="game-main">
        <div class="game-head"><span class="cap">what will be written</span>
          <span class="hint">${plan ? `${plural(plan.rows.length, "file")} · ${plan.counts.new} new · ${plan.counts.update} to update · ` +
            `${plan.counts.unchanged} unchanged · ${changed} changed in Godot` : ""}</span></div>
        ${plan === null
          ? (problem ? html`<${EmptyState} inline needs title="needs a Godot game folder">Choose the folder that holds
              project.godot.<//>` : html`<${Loading} inline>reading the level…<//>`)
          : html`<div class="game-table-wrap"><table class="game-table" aria-label="files to write">
              <thead><tr><th>file</th><th>size</th><th>state</th></tr></thead>
              <tbody>${plan.rows.map((row) => html`<tr key=${row.path}>
                <td class="mono">${row.path}</td>
                <td class="mono dim">${bytesText(row.size)}</td>
                <td><span class=${"badge " + STATES[row.state][1]}>${STATES[row.state][0]}</span></td>
              </tr>`)}</tbody>
            </table></div>`}
        ${changed > 0 && html`<p class="hint warn">${plural(changed, "file")} changed in Godot since the workbench wrote ${changed === 1 ? "it" : "them"}:
            writing replaces what was added there.</p>
          <${Segmented} label="files changed in Godot" value=${conflicts} options=${CONFLICTS} onChange=${setConflicts} />`}
        ${plan?.held.length > 0 && html`<div class="lv-held"><span class="cap">not going</span>
          ${plan.held.map((h, i) => html`<span key=${i} class="hint"><b>${h.name}</b>: ${h.why}</span>`)}</div>`}
      </div>
    </div>
    <div class="dialog-footer">
      <span class="hint game-foot">Godot 4.3 or newer: Parallax2D and TileMapLayer</span>
      <button type="button" class="btn text" onClick=${onClose}>cancel</button>
      <button type="button" class="btn filled" disabled=${busy || !plan || writes === 0} onClick=${go}>
        ${plan && writes === 0 ? "nothing to write" : `export ${plural(writes, "file")}`}</button>
    </div>
  </${Dialog}>`;
}
