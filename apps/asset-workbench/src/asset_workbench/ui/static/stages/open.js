"use strict";

// The open stage: where a project begins. A folder browser on the left; the
// folder chosen and the one action that opens it on the right. Adapted from
// the extract stage sprite-workbench's own app had, without the "from video"
// half -- an asset-workbench project is just a workspace folder. The second button opens
// it straight onto the build steps, whose start page imports a folder or a video.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { IconArrowUp, IconFolder } from "../ui/icons.js";

// `intent` is "frames" when the landing page's footage door led here: the primary
// button then is the one that skips the make steps.
export function OpenStage({ onOpened, onOpenedForFrames, intent }) {
  const footage = intent === "frames" && Boolean(onOpenedForFrames);
  const [path, setPath] = useState("");
  const [parent, setParent] = useState(null);
  const [entries, setEntries] = useState([]);
  const [busy, setBusy] = useState(false);
  const showBanner = useBanner();

  const browse = (target) => {
    api
      .browse(target || undefined, "folder")
      .then((payload) => {
        setPath(payload.path || "");
        setParent(payload.parent);
        setEntries(payload.entries);
      })
      .catch((error) => showBanner(error, true));
  };

  useEffect(() => browse(), []);

  const openFolder = (then = onOpened) => {
    setBusy(true);
    api.projects
      .openPath(path)
      .then(([data, id]) => then(data, id))
      .catch((error) => {
        showBanner(error, true);
        setBusy(false);
      });
  };

  return html`<div class="stage">
    <div class="stage-head"><span class="stage-title">open a project</span></div>
    <div class="cards">
      <div
        class="card wide"
        onKeyDown=${(event) => {
          if (event.key === "Enter" && event.target.tagName === "INPUT") browse(event.target.value);
        }}
      >
        <div class="card-label">browse</div>
        <div class="browse-bar">
          <input class="select text" title="type or paste a path, then press Enter"
            value=${path} placeholder="paste a path…"
            onInput=${(event) => setPath(event.target.value)} />
          <button class="btn tonal" title="up one folder" disabled=${parent == null}
                  onClick=${() => browse(parent)}>
            <${IconArrowUp} size=${14} /> up
          </button>
        </div>
        <ul class="browse-list">
          ${entries.map(
            (entry) => html`<li key=${entry.path}>
              <button onClick=${() => browse(entry.path)}>
                <${IconFolder} size=${14} /> ${entry.name}
              </button>
            </li>`
          )}
        </ul>
        ${entries.length === 0 && html`<p class="hint">no subfolders here</p>`}
      </div>

      <div class="card">
        <div class="card-label">workspace folder</div>
        ${path
          ? html`<div class="path" title=${path}>${path}</div>`
          : html`<div class="path placeholder">choose a folder on the left</div>`}
        <p class="hint">renders/ and frames/ live under the folder you open; the workbench keeps its own state, prompts included, in .asset-workbench/</p>
        <button class=${"btn " + (footage ? "tonal" : "filled")} disabled=${!path || busy}
          onClick=${() => openFolder()}>
          ${busy ? "opening…" : "open folder"}
        </button>
        ${onOpenedForFrames && html`<button class=${"btn " + (footage ? "filled" : "tonal")} disabled=${!path || busy}
          title="skip the make steps: bring in a folder of images or a video and work on those"
          onClick=${() => openFolder(onOpenedForFrames)}>open and start from frames or video</button>`}
      </div>
    </div>
  </div>`;
}

// The open step of a project that is already open: where it lives, and a way
// to start another. Another folder means another project, from the "+" tab.
export function SourceStage({ state, onNewProject }) {
  return html`<div class="stage">
    <div class="stage-head"><span class="stage-title">project</span></div>
    <div class="cards">
      <div class="card solo">
        <div class="card-label">workspace folder</div>
        <div class="path" title=${state.folder}>${state.folder}</div>
        <p class="hint">this project's renders land under ${state.renders_dir}</p>
        <button class="btn tonal" onClick=${onNewProject}>open another project</button>
      </div>
    </div>
  </div>`;
}
