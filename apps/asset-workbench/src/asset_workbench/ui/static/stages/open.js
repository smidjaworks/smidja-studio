"use strict";

// The open dialog: where a project begins, from the tabs' "+ open" menu or the landing page's
// doors. A folder browser on the left, closed projects on the right, and the footer's two ways
// in: open the folder as a project, or open it straight onto the build steps, whose start page
// imports a folder or a video. Cancel leaves the page where it was; no half-made tab is left.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { Dialog } from "../ui/dialog.js";
import { IconArrowUp, IconFolder } from "../ui/icons.js";

// `intent` is "frames" when the footage door led here: the primary button then is the one that
// skips the make steps. `closed` is the projects closed from their tab, newest first.
export function OpenDialog({ intent, closed = [], onOpened, onOpenedForFrames, onReopen, onClose }) {
  const footage = intent === "frames";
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

  const openFolder = (then) => {
    setBusy(true);
    api.projects
      .openPath(path)
      .then(([data, id]) => then(data, id))
      .catch((error) => {
        showBanner(error, true);
        setBusy(false);
      });
  };

  return html`<${Dialog} wide label="open a project" onClose=${onClose}>
    <div class="dialog-header"><span>open a project</span></div>
    <div class="dialog-body handoff open-dialog">
      <div class="handoff-main"
        onKeyDown=${(event) => {
          if (event.key === "Enter" && event.target.tagName === "INPUT") browse(event.target.value);
        }}>
        <div class="browse-bar">
          <input class="select text" aria-label="path" title="type or paste a path, then press Enter"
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
                ${entry.project && html`<span class="badge info" title="the workbench has worked in this folder">project</span>`}
              </button>
            </li>`
          )}
        </ul>
        ${entries.length === 0 && html`<p class="hint">no subfolders here</p>`}
      </div>

      <div class="handoff-side">
        <div class="handoff-field">
          <div class="card-label">closed projects</div>
          ${closed.length === 0
            ? html`<p class="hint">a project closed from its tab shows here, to bring back</p>`
            : html`<ul class="browse-list">
                ${closed.map((entry) => html`<li key=${entry.path}>
                  <button title=${entry.path} onClick=${() => onReopen(entry)}>
                    <${IconFolder} size=${14} /> ${entry.label}
                  </button>
                </li>`)}
              </ul>`}
        </div>
        <p class="hint">renders/ and frames/ live under the folder you open; the workbench keeps its own state, prompts included, in .asset-workbench/</p>
      </div>
    </div>
    <div class="dialog-footer open-foot">
      <span class="open-path" title=${path}>${path || "choose a folder"}</span>
      <button class="btn text" onClick=${onClose}>cancel</button>
      <button class=${"btn " + (footage ? "filled" : "tonal")} disabled=${!path || busy}
        title="skip the make steps: bring in a folder of images or a video and work on those"
        onClick=${() => openFolder(onOpenedForFrames)}>open on frames or video</button>
      <button class=${"btn " + (footage ? "tonal" : "filled")} disabled=${!path || busy}
        onClick=${() => openFolder(onOpened)}>${busy ? "opening…" : "open project"}</button>
    </div>
  </${Dialog}>`;
}
