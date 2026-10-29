"use strict";

// Export game assets: the catalog's finished animations, packed and written into the game's folder.
// The left column says where and how (engine, folder, the id the game loads a sheet by, which
// sheets, what else); the right shows exactly what would be written, a row per sheet and the
// assets.json it keeps. A sheet whose frames' height drifts is held back -- unticked, and says so --
// and any row can be ticked to export it anyway. With a folder chosen, each row also says what its
// files are there: new, an update of what was written last, or changed in the game since (or never
// written by the workbench); a changed file is kept unless the user says replace, and what is the
// same is not written again. The server does the planning and the writing (exports/game.py).

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { useBanner } from "../../ui/banner.js";
import { Check, Segmented } from "../../ui/toggles.js";
import { TextField } from "../../ui/fields.js";
import { conflictChoices } from "../../shared/exportdialog.js";
import { FolderField, useFolder } from "../../shared/folder_browser.js";
import { usePref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import { useAction } from "../../ui/action.js";
import { folderName, plural } from "../../lib/format.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import { IconChecklist } from "../../ui/icons.js";

const ENGINES = [["godot", "Godot"], ["unity", "Unity"], ["plain", "plain"]];
const WHICH = [["approved", "approved"], ["review", "+ review"], ["all", "all"]];
const CONFLICTS = conflictChoices("the game's");
const DEFAULTS = {
  engine: "godot", folder: "", pattern: "{character}/{animation}_{direction}", which: "approved",
  frame_data: true, manifest: true, hold_drift: true,
};
const valid = (v) => v && typeof v === "object" && ENGINES.some(([id]) => id === v.engine) && WHICH.some(([id]) => id === v.which);

export function GameExport({ onClose }) {
  const showBanner = useBanner();
  const [opts, setOpts] = usePref("export.game", DEFAULTS, { valid });
  const [plan, setPlan] = useState(null);
  // The ticks the user changed from what the plan suggested, by animation id.
  const [ticks, setTicks] = useState({});
  const [conflicts, setConflicts] = useState("keep");
  const { busy, run } = useAction();
  const set = (patch) => setOpts({ ...opts, ...patch });
  const where = useFolder("folder", { value: opts.folder, onChange: (folder) => set({ folder }) });
  // A remembered `replace` from before the conflict choice is not sent.
  const { replace: _replace, ...kept } = opts;
  const body = { ...kept, folder: opts.folder.trim(), pattern: opts.pattern.trim() };

  const ticked = (row) => (row.animation_id in ticks ? ticks[row.animation_id] : row.on) && row.exportable;
  const chosen = plan ? plan.rows.filter(ticked).map((r) => r.animation_id) : [];

  // The plan again after a pause, as a path or a pattern is typed; the ticks go with it to the preview.
  const key = JSON.stringify([body, chosen]);
  useEffect(() => {
    let current = true;
    const timer = setTimeout(() => {
      api.catalog.gamePlan({ ...body, only: plan ? chosen : null })
        .then((answer) => current && setPlan(answer))
        .catch((e) => { if (current) { setPlan(null); showBanner.error(e); } });
    }, plan ? 350 : 0);
    return () => { current = false; clearTimeout(timer); };
  }, [key]);

  const held = plan ? plan.rows.filter((r) => !r.on && r.exportable && !(r.animation_id in ticks)) : [];
  const summary = plan ? `${plan.rows.filter((r) => r.on).length} ready · ${plan.rows.filter((r) => !r.on).length} held back` : "";
  const counts = plan?.counts;
  const changed = counts ? counts.changed : 0;
  const foot = counts && body.folder
    ? `${counts.new} new · ${counts.update} to update · ${changed} changed in the game; what is the same is not written again`
    : "nothing outside the game's folder is written";

  const go = () =>
    run(() => api.catalog.gameExport({ ...body, only: chosen, conflicts }), {
      say: (done) => {
        const where = done.manifest ? ` and ${folderName(done.manifest)}` : "";
        const left = done.skipped.length ? `; skipped ${done.skipped.map((s) => `${s.id} (${s.why})`).join(", ")}` : "";
        return `wrote ${plural(done.written.length, "sheet")}${where} to ${body.folder}${left}`;
      },
      onDone: onClose,
    });

  return html`<${Dialog} wide label="export game assets" locked=${busy} onClose=${onClose} className="game-export">
    <${DialogHeader} disabled=${busy} onClose=${onClose}
      title=${html`export game assets <span class="hint">approved sheets of the catalog, written into the game's folder</span>`} />
    <div class="dialog-body game-body">
      <div class="game-side">
        <span class="cap">where</span>
        <${Segmented} wide label="engine" value=${opts.engine} options=${ENGINES} onChange=${(engine) => set({ engine })} />
        <${FolderField} folder=${where} label="game folder"
          hint="The game's folder, already there. Nothing outside it is written." />
        <${TextField} label="id pattern" value=${opts.pattern} placeholder="{character}/{animation}_{direction}"
          onInput=${(e) => set({ pattern: e.currentTarget.value })} />
        <span class="hint">{character} {animation} {direction} · the id the game loads a sheet by</span>
        <span class="cap">which</span>
        <${Segmented} wide label="which sheets" value=${opts.which} options=${WHICH} onChange=${(which) => set({ which })} />
        <span class="cap">also</span>
        <${Check} label="frame data: pivots, boxes, points" checked=${opts.frame_data}
          onChange=${(e) => set({ frame_data: e.currentTarget.checked })} />
        <${Check} label="assets.json manifest" checked=${opts.manifest}
          onChange=${(e) => set({ manifest: e.currentTarget.checked })} />
        <${Check} label="hold back sets whose height drifts" checked=${opts.hold_drift}
          onChange=${(e) => set({ hold_drift: e.currentTarget.checked })} />
      </div>
      <div class="game-main">
        <div class="game-head"><span class="cap">what will be written</span><span class="hint">${summary}</span></div>
        ${plan === null
          ? html`<${Loading} inline>reading the catalog…<//>`
          : plan.rows.length === 0
          ? html`<${EmptyState} inline icon=${IconChecklist} title="nothing at this status">Link a frame set to an animation in the
              coverage matrix, or choose “+ review” or “all”.<//>`
          : html`<div class="game-table-wrap"><table class="game-table" aria-label="sheets to export">
              <thead><tr><th></th><th>id</th><th>files</th><th>size</th><th>state</th></tr></thead>
              <tbody>
                ${plan.rows.map((row) => html`<tr key=${row.animation_id}>
                  <td><${Check} ariaLabel=${`export ${row.id}`} checked=${ticked(row)} disabled=${!row.exportable}
                    onChange=${(e) => setTicks({ ...ticks, [row.animation_id]: e.currentTarget.checked })} /></td>
                  <td class="mono">${row.id}</td>
                  <td class="mono dim">${row.files.join(" ")}</td>
                  <td class="mono">${row.size}</td>
                  <td><span class=${"badge " + row.tone} title=${row.note || ""}>${row.state}</span></td>
                </tr>`)}
              </tbody>
            </table></div>`}
        ${held.length > 0 && html`<p class="hint">${held[0].id} is held back${held[0].note ? `: ${held[0].note}` : ""}.
          Tick it to export it anyway${held.length > 1 ? ` (${held.length - 1} more held back)` : ""}.</p>`}
        ${changed > 0 && html`<p class="hint warn">${plural(changed, "file")} in the game's folder changed since the workbench
            wrote ${changed === 1 ? "it" : "them"}, or ${changed === 1 ? "was" : "were"} never written by it.</p>
          <${Segmented} label="files changed in the game" value=${conflicts} options=${CONFLICTS} onChange=${setConflicts} />`}
        <span class="cap">assets.json</span>
        <pre class="cat-preview" aria-label="assets.json">${plan ? plan.manifest : "…"}</pre>
      </div>
    </div>
    <div class="dialog-footer">
      <span class="hint game-foot">${foot}</span>
      <button type="button" class="btn text" onClick=${onClose}>cancel</button>
      <button type="button" class="btn filled" disabled=${busy || !body.folder || chosen.length === 0} onClick=${go}>
        export ${plural(chosen.length, "sheet")}</button>
    </div>
  </${Dialog}>`;
}
