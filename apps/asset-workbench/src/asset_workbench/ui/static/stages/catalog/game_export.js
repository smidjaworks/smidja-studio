"use strict";

// Export game assets: the catalog's finished animations, packed and written into the game's folder.
// The left column says where and how (engine, folder, the id the game loads a sheet by, which
// sheets, what else); the right shows exactly what would be written, a row per sheet and the
// assets.json it keeps. A sheet whose frames' height drifts is held back -- unticked, and says so --
// and any row can be ticked to export it anyway. The server does the planning and the writing.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { Dialog } from "../../ui/dialog.js";
import { useBanner } from "../../ui/banner.js";
import { Check, Segmented, Switch, TextField } from "../../ui/components.js";
import { IconX } from "../../ui/icons.js";
import { FolderField } from "../../shared/exportdialog.js";
import { usePref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";

const ENGINES = [["godot", "Godot"], ["unity", "Unity"], ["plain", "plain"]];
const WHICH = [["approved", "approved"], ["review", "+ review"], ["all", "all"]];
const DEFAULTS = {
  engine: "godot", folder: "", pattern: "{character}/{animation}_{direction}", which: "approved",
  frame_data: true, manifest: true, hold_drift: true, replace: false,
};
const valid = (v) => v && typeof v === "object" && ENGINES.some(([id]) => id === v.engine) && WHICH.some(([id]) => id === v.which);

export function GameExport({ onClose }) {
  const showBanner = useBanner();
  const [opts, setOpts] = usePref("export.game", DEFAULTS, { valid });
  const [plan, setPlan] = useState(null);
  // The ticks the user changed from what the plan suggested, by animation id.
  const [ticks, setTicks] = useState({});
  const [busy, setBusy] = useState(false);
  const set = (patch) => setOpts({ ...opts, ...patch });
  const body = { ...opts, folder: opts.folder.trim(), pattern: opts.pattern.trim() };

  const ticked = (row) => (row.animation_id in ticks ? ticks[row.animation_id] : row.on) && row.exportable;
  const chosen = plan ? plan.rows.filter(ticked).map((r) => r.animation_id) : [];

  // The plan again after a pause, as a path or a pattern is typed; the ticks go with it to the preview.
  const key = JSON.stringify([body, chosen]);
  useEffect(() => {
    let current = true;
    const timer = setTimeout(() => {
      api.catalog.gamePlan({ ...body, only: plan ? chosen : null })
        .then((answer) => current && setPlan(answer))
        .catch((e) => { if (current) { setPlan(null); showBanner(e, true); } });
    }, plan ? 350 : 0);
    return () => { current = false; clearTimeout(timer); };
  }, [key]);

  const held = plan ? plan.rows.filter((r) => !r.on && r.exportable && !(r.animation_id in ticks)) : [];
  const summary = plan ? `${plan.rows.filter((r) => r.on).length} ready · ${plan.rows.filter((r) => !r.on).length} held back` : "";

  const go = () => {
    setBusy(true);
    api.catalog.gameExport({ ...body, only: chosen })
      .then((done) => {
        const where = done.manifest ? ` and ${done.manifest.split(/[\\/]/).pop()}` : "";
        const left = done.skipped.length ? `; skipped ${done.skipped.map((s) => `${s.id} (${s.why})`).join(", ")}` : "";
        showBanner(`wrote ${done.written.length} sheet${done.written.length === 1 ? "" : "s"}${where} to ${body.folder}${left}`);
        onClose();
      })
      .catch((e) => showBanner(e, true))
      .finally(() => setBusy(false));
  };

  return html`<${Dialog} wide label="export game assets" onClose=${onClose} className="game-export">
    <div class="dialog-header">
      <span>export game assets <span class="hint">approved sheets of the catalog, written into the game's folder</span></span>
      <button type="button" class="icon-btn" title="close" aria-label="close" onClick=${onClose}><${IconX} size=${15} /></button>
    </div>
    <div class="dialog-body game-body">
      <div class="game-side">
        <span class="cap">where</span>
        <${Segmented} wide label="engine" value=${opts.engine} options=${ENGINES} onChange=${(engine) => set({ engine })} />
        <${FolderField} label="game folder" value=${opts.folder} onChange=${(folder) => set({ folder })}
          hint="Made if it is not there. Nothing outside it is written." />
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
        <${Switch} label="replace existing files" checked=${opts.replace}
          onChange=${(e) => set({ replace: e.currentTarget.checked })} />
      </div>
      <div class="game-main">
        <div class="game-head"><span class="cap">what will be written</span><span class="hint">${summary}</span></div>
        ${plan === null
          ? html`<p class="hint">reading the catalog…</p>`
          : plan.rows.length === 0
          ? html`<p class="hint">No animation links a frame set at this status yet. Link one in the coverage matrix, or choose
              “+ review” or “all”.</p>`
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
        <span class="cap">assets.json</span>
        <pre class="cat-preview" aria-label="assets.json">${plan ? plan.manifest : "…"}</pre>
      </div>
    </div>
    <div class="dialog-footer">
      <span class="hint game-foot">a file that is already there is skipped, unless you replace</span>
      <button type="button" class="btn tonal" onClick=${onClose}>cancel</button>
      <button type="button" class="btn filled" disabled=${busy || !body.folder || chosen.length === 0} onClick=${go}>
        export ${chosen.length} sheet${chosen.length === 1 ? "" : "s"}</button>
    </div>
  </${Dialog}>`;
}
