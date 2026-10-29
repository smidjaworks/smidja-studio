"use strict";

// The game place's pipelines tab (canvas 2026-10-24, 4A): every ComfyUI preset the open game can
// use, a row each, in one table. "whose" says in words whether it is this game's (its pipelines/
// folder), everywhere's (the workflow folder in settings › comfyui) or a starter (bundled,
// read-only); "used for" which step picks it. Here a preset is imported, copied between this game
// and everywhere, given its kind by hand and removed; generate's pipeline step only chooses.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { plural } from "../lib/format.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { Segmented } from "../ui/toggles.js";
import { SelectBox } from "../ui/select.js";
import { IconComfy, IconImage, IconPlus } from "../ui/icons.js";
import { FolderField, useFolder } from "./folder_browser.js";
import { KINDS, KindTag, PipelineIcon, becauseLine, kindOf } from "./pipeline_kind.js";
import { RemoveDialog } from "./remove_dialog.js";
import { EmptyState, Loading } from "../ui/empty.js";

export const WHOSE = {
  project: { word: "this game", hint: "kept in this game's pipelines folder" },
  global: { word: "everywhere", hint: "kept in your workflow folder, shared by every game" },
  starter: { word: "starter", hint: "bundled with the workbench; add it to make it yours" },
};
const ORDER = ["project", "global", "starter"];

// "imported wan.json into this game: a video pipeline, since it saves with VHS_VideoCombine",
// then what this ComfyUI lacks to run it (`check`, the import's answer), or that it could not be asked.
function importedLine(wf, into, check) {
  const kind = kindOf(wf.type);
  const where = into === "project" ? "into this game" : "everywhere";
  const line = `imported ${wf.name} ${where}: ${kind === "image" || kind === "audio" ? "an" : "a"} ${kind} pipeline, since it ${becauseLine(wf)}`;
  if (!check) return line;
  if (!check.live) return `${line}. Not checked: ComfyUI is not reachable.`;
  const lacks = lacksLine(check.missing, check.values);
  return lacks ? `${line}; ${lacks}.` : line;
}

// "this ComfyUI lacks KSamplerX and juggernaut.safetensors (ckpt_name)", or "" when it has all.
export function lacksLine(nodes = [], values = []) {
  const all = [...nodes, ...values.map((v) => `${v.value} (${v.input})`)];
  if (!all.length) return "";
  return "this ComfyUI lacks " + (all.length === 1 ? all[0] : all.slice(0, -1).join(", ") + " and " + all.at(-1));
}

const lacksOf = (compat, wf) => ({
  nodes: (compat && compat.missing[wf.ref]) || [],
  values: (compat && compat.values?.[wf.ref]) || [],
});

// Whether this ComfyUI has everything a preset uses (false too while it is unknown).
export const runsHere = (compat, wf) => {
  if (!compat || !compat.live) return false;
  const { nodes, values } = lacksOf(compat, wf);
  return !nodes.length && !values.length;
};

// A file is a model, a LoRA or such; anything else a setting this ComfyUI does not offer.
const isFile = (v) => /\.[a-z0-9]{2,12}$/i.test(v.value);

// The badge for a preset this ComfyUI cannot run, or nothing: its missing node or file when it
// is one, else the counts ("missing 2 nodes · 1 file").
export function LacksBadge({ compat, wf }) {
  const { nodes, values } = lacksOf(compat, wf);
  if (!nodes.length && !values.length) return null;
  const files = values.filter(isFile).length, settings = values.length - files;
  const word = nodes.length + values.length === 1
    ? (nodes[0] || values[0].value)
    : [nodes.length && plural(nodes.length, "node"), files && plural(files, "file"), settings && plural(settings, "setting")]
      .filter(Boolean).join(" · ");
  return html`<span class="badge warn" title=${lacksLine(nodes, values)}>missing ${word}</span>`;
}

// What the ComfyUI check says about one preset, in a cell.
function NodesCell({ compat, wf }) {
  if (compat === null) return html`<span class="hint">checking…</span>`;
  if (!compat.live) return html`<span class="hint" title="ComfyUI is not reachable">not checked</span>`;
  return runsHere(compat, wf)
    ? html`<span class="hint">all ${wf.class_types.length} nodes</span>`
    : html`<${LacksBadge} compat=${compat} wf=${wf} />`;
}

// `current` is the ref generate uses; `onCleared()` when removing it dropped the choice;
// `onChanged()` after anything that changes what a step shows (a kind set by hand).
export function PipelinesTab({ current, onCleared, onChanged }) {
  const showBanner = useBanner();
  const [workflows, setWorkflows] = useState(null);
  const [compat, setCompat] = useState(null);
  const [only, setOnly] = useState("all");
  const [into, setInto] = useState("project");
  const [importing, setImporting] = useState(false);
  const [removing, setRemoving] = useState(null);
  const folder = useFolder("workflow");

  useEffect(() => { api.generate.workflows().then((d) => setWorkflows(d.workflows)).catch((e) => showBanner.error(e)); }, []);
  useEffect(() => {
    if (workflows === null) return;
    api.generate.compat().then(setCompat).catch(() => setCompat({ live: false, missing: {} }));
  }, [workflows && workflows.length]);

  const copy = (path, scope, line) =>
    api.generate.importWorkflow(path, scope)
      .then((data) => {
        setWorkflows(data.workflows);
        setImporting(false);
        const check = data.check;
        // A pipeline this ComfyUI cannot run is still kept; the toast warns until it is read.
        (check && check.live && (check.missing.length || check.values.length) ? showBanner.warn : showBanner)(line(data.imported, check));
      })
      .catch((error) => showBanner.error(error));
  const importFile = (path) => copy(path, into, (wf, check) => importedLine(wf, into, check));
  const copyTo = (wf, scope) => copy(wf.path, scope, () => `copied ${wf.name} ${scope === "project" ? "into this game" : "everywhere"}`);

  const remove = (wf) =>
    api.generate.removeWorkflow(wf.ref)
      .then((data) => {
        setWorkflows(data.workflows);
        if (current && data.pipeline == null && onCleared) onCleared();
        showBanner.done(`removed ${wf.name}`);
      })
      .catch((error) => showBanner.error(error));

  const setKind = (wf, kind) =>
    api.generate.setKind(wf.ref, kind || null)
      .then((data) => {
        setWorkflows(data.workflows);
        if (onChanged) onChanged();
        showBanner(kind ? `${wf.name} is treated as ${kind} now` : `${wf.name} is back to its guess, ${data.workflow.type}`);
      })
      .catch((error) => showBanner.error(error));

  if (workflows === null) return html`<${Loading}>reading the pipelines…<//>`;
  const kindCounts = Object.keys(KINDS)
    .map((k) => [k, workflows.filter((w) => kindOf(w.type) === k).length])
    .filter(([, n]) => n > 0);
  const rows = workflows
    .filter((w) => only === "all" || kindOf(w.type) === only)
    .sort((a, b) => ORDER.indexOf(a.scope) - ORDER.indexOf(b.scope) || a.name.localeCompare(b.name));
  // A preset already in the other scope under the same name is not offered there again.
  const has = (scope, name) => workflows.some((w) => w.scope === scope && w.name === name);
  const usedFor = (wf) => (wf.ref === current ? html`generate <span class="hint">(chosen)</span>`
    : kindOf(wf.type) === "text" ? "describe" : html`<span class="hint">–</span>`);

  return html`<div class="game-tab">
    <div class="game-tab-tools">
      ${kindCounts.length > 1 && html`<${Segmented} className="pkinds" label="show" value=${only} onChange=${setOnly}
        options=${[["all", workflows.length], ...kindCounts].map(([k, n]) => ({ value: k, className: k === "all" ? "" : "k-" + k, label: html`${k} <span class="mono">${n}</span>` }))} />`}
      <span class="grow"></span>
      <span class="hint">import into</span>
      <${Segmented} label="import into" value=${into} onChange=${setInto}
        options=${[{ value: "project", label: "this game" }, { value: "global", label: "everywhere" }]} />
      <button type="button" class="btn filled small" onClick=${() => { if (importing) setImporting(false); else { setImporting(true); folder.browse(); } }}>
        <${IconPlus} size="sm" /> ${importing ? "cancel import" : "import workflow…"}</button>
    </div>
    ${importing && html`<div class="pipes-import">
      <${FolderField} folder=${folder} open fileIcon=${IconImage} onFile=${importFile} empty="no subfolders or workflows here" />
    </div>`}
    ${rows.length === 0
      ? html`<${EmptyState} inline icon=${IconComfy} title=${`no ${only === "all" ? "" : only + " "}pipelines yet`}>Import a
          ComfyUI workflow.<//>`
      : html`<table class="disk-table pipes-table" aria-label="pipelines">
          <thead><tr>
            <th scope="col">pipeline</th><th scope="col">kind</th><th scope="col">whose</th>
            <th scope="col">ComfyUI has it</th><th scope="col">used for</th><th scope="col"><span class="sr-only">actions</span></th>
          </tr></thead>
          <tbody>
            ${rows.map((wf) => html`<tr key=${wf.ref} class=${wf.ref === current ? "on" : ""}>
              <th scope="row"><span class="pipes-name">
                <span class=${"p-icon k-" + kindOf(wf.type)}><${PipelineIcon} type=${wf.type} /></span>
                <span title=${wf.path}>${wf.name}</span></span></th>
              <td><${KindTag} type=${wf.type} /></td>
              <td><span class=${"whose whose-" + wf.scope} title=${WHOSE[wf.scope].hint}>${WHOSE[wf.scope].word}</span></td>
              <td><${NodesCell} compat=${compat} wf=${wf} /></td>
              <td>${usedFor(wf)}</td>
              <td class="pipes-actions">
                ${wf.scope !== "project" && !has("project", wf.name) && html`<button type="button" class="btn text small"
                  onClick=${() => copyTo(wf, "project")}>${wf.scope === "starter" ? "add to this game" : "copy into this game"}</button>`}
                ${wf.scope !== "global" && !has("global", wf.name) && html`<button type="button" class="btn text small"
                  onClick=${() => copyTo(wf, "global")}>${wf.scope === "starter" ? "add everywhere" : "copy everywhere"}</button>`}
                ${wf.scope !== "starter" && html`<${SelectBox} label=${`treat ${wf.name} as`} value=${wf.set_by_hand ? wf.type : ""}
                  options=${[["", `${wf.guessed} (the guess)`], ...Object.keys(KINDS).map((k) => [k, k])]}
                  onChange=${(e) => setKind(wf, e.currentTarget.value)} />`}
                ${wf.scope !== "starter" && html`<button type="button" class="btn text small danger-text"
                  onClick=${() => setRemoving(wf)}>remove…</button>`}
              </td>
            </tr>`)}
          </tbody>
        </table>
        <p class="hint disk-note">this game: its pipelines/ folder · everywhere: the workflow folder in settings › comfyui ·
          starters: come with the workbench, read-only. Generate's pipeline step chooses among them.</p>`}
    ${removing && html`<${RemoveDialog} what=${removing.name} kind="pipeline"
      stays="Renders made with it stay." onConfirm=${() => remove(removing)} onClose=${() => setRemoving(null)} />`}
  </div>`;
}
