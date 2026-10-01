"use strict";

// The pipeline stage: import ComfyUI presets and pick the one this project
// renders with. Each preset wears an icon for its kind -- image, video or
// music -- inferred from the workflow's own output nodes on the server.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../html.js";
import * as api from "../api.js";
import { useBanner } from "../banner.js";
import {
  IconArrowRight,
  IconArrowUp,
  IconCheck,
  IconComfy,
  IconFilm,
  IconFolder,
  IconImage,
  IconMusic,
  IconPlus,
} from "../icons.js";

const PIPELINE_ICON = { image: IconImage, video: IconFilm, music: IconMusic };

function PipelineIcon({ type, size = 16 }) {
  const Icon = PIPELINE_ICON[type] || IconImage;
  return html`<${Icon} size=${size} />`;
}

export function PipelineStage({ selected, onSelect, onContinue, comfyHost }) {
  const showBanner = useBanner();
  const [workflows, setWorkflows] = useState([]);
  const [importing, setImporting] = useState(false);
  const [path, setPath] = useState("");
  const [parent, setParent] = useState(null);
  const [entries, setEntries] = useState([]);

  useEffect(() => {
    api.generate.workflows().then((d) => setWorkflows(d.workflows)).catch((e) => showBanner(e, true));
  }, []);

  const browse = (target) => {
    api
      .browse(target || undefined, "workflow")
      .then((payload) => {
        setPath(payload.path || "");
        setParent(payload.parent);
        setEntries(payload.entries);
      })
      .catch((error) => showBanner(error, true));
  };

  const startImport = () => {
    setImporting(true);
    browse();
  };

  const importFile = (filePath) =>
    api.generate
      .importWorkflow(filePath)
      .then((data) => {
        setWorkflows(data.workflows);
        onSelect(data.imported.name);
        setImporting(false);
        showBanner(`imported ${data.imported.name}`);
      })
      .catch((error) => showBanner(error, true));

  // ComfyUI can't be told to preload a particular workflow from outside, so the
  // best we can do is open it (the same frontend ComfyUI Desktop serves) and put
  // the chosen preset's path on the clipboard, ready for its Workflow > Open.
  const openInComfy = async () => {
    if (!comfyHost) return;
    window.open(comfyHost, "_blank", "noopener");
    const path = workflows.find((w) => w.name === selected)?.path;
    if (!path) {
      showBanner("opened ComfyUI");
      return;
    }
    try {
      await navigator.clipboard.writeText(path);
      showBanner("opened ComfyUI — preset path copied; load it with Workflow ▸ Open or by dragging the file in");
    } catch {
      showBanner(`opened ComfyUI — load this preset: ${path}`);
    }
  };

  return html`
    <div class="stage">
      <div class="stage-head">
        <span class="stage-title">choose a pipeline</span>
        <span class="grow"></span>
        <div class="actions">
          <button class="btn comfy" disabled=${!comfyHost} onClick=${openInComfy}
            title=${comfyHost
              ? "open ComfyUI and copy the selected preset's path"
              : "set the ComfyUI host in settings first"}>
            <${IconComfy} size=${15} /> open in ComfyUI
          </button>
          <button class="btn tonal" onClick=${importing ? () => setImporting(false) : startImport}>
            <${IconPlus} size=${14} /> ${importing ? "cancel import" : "import preset"}
          </button>
          <button class="btn filled" disabled=${!selected} onClick=${onContinue}>
            continue to prompts <${IconArrowRight} size=${14} />
          </button>
        </div>
      </div>

      <div class="stage-body">
      ${importing &&
      html`<div class="card wide"
        onKeyDown=${(event) => {
          if (event.key === "Enter" && event.target.tagName === "INPUT") browse(path);
        }}>
        <div class="card-label">import a ComfyUI preset (Save API Format .json)</div>
        <div class="browse-bar">
          <input class="select text" title="type or paste a path, then press Enter"
            value=${path} placeholder="paste a path…"
            onInput=${(event) => setPath(event.target.value)} />
          <button class="btn tonal" title="up one folder" disabled=${parent == null}
                  onClick=${() => browse(parent)}><${IconArrowUp} size=${14} /> up</button>
        </div>
        <ul class="browse-list">
          ${entries.map(
            (entry) => html`<li key=${entry.path}>
              <button onClick=${() =>
                entry.kind === "dir" ? browse(entry.path) : importFile(entry.path)}>
                <${entry.kind === "dir" ? IconFolder : IconImage} size=${14} /> ${entry.name}
              </button>
            </li>`
          )}
        </ul>
        ${entries.length === 0 && html`<p class="hint">no subfolders or presets here</p>`}
      </div>`}

      ${workflows.length === 0
        ? html`<div class="muted">No presets yet. Import a ComfyUI workflow exported with
            "Save (API Format)"; it lands in your workflow folder, created on first import.</div>`
        : html`<div class="preset-list">
            ${workflows.map(
              (wf) => html`<button class=${"preset" + (wf.name === selected ? " on" : "")}
                key=${wf.name} onClick=${() => onSelect(wf.name)}>
                <span class="p-icon"><${PipelineIcon} type=${wf.type} /></span>
                <span class="p-name">${wf.name}</span>
                <span class="p-type">${wf.type}</span>
                ${wf.name === selected && html`<span class="p-check"><${IconCheck} size=${15} /></span>`}
              </button>`
            )}
          </div>`}
      </div>
    </div>
  `;
}
