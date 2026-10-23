"use strict";

// Browsing the disk for a folder or a file: the path box (type or paste, Enter to go), up one
// folder, and the folder's entries. The open dialog picks a folder, the pipeline dialog a workflow,
// the frame import a folder of images or a video; `pick` says which, and the server lists only
// what fits (/browse).

import { useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { IconArrowUp, IconFolder } from "../ui/icons.js";
import { TextField } from "../ui/components.js";

// The folder being shown and how to move. Only the newest listing counts: an older one landing
// late would put the path back, and typing counts as newer, so a listing in flight never wipes
// what was typed. `browse()` with no path starts where the server says (the project, or home).
export function useFolder(pick) {
  const showBanner = useBanner();
  const [path, setPathState] = useState("");
  const [parent, setParent] = useState(null);
  const [entries, setEntries] = useState([]);
  const latest = useRef(0);
  const browse = (target) => {
    const mine = ++latest.current;
    return api
      .browse(target || undefined, pick)
      .then((payload) => {
        if (mine !== latest.current) return;
        setPathState(payload.path || "");
        setParent(payload.parent);
        setEntries(payload.entries);
      })
      .catch((error) => showBanner(error, true));
  };
  const setPath = (text) => {
    latest.current += 1;
    setPathState(text);
  };
  return { path, setPath, parent, entries, browse, started: () => latest.current > 0 };
}

// `folder` is useFolder's. A folder entry opens; a file entry calls `onFile(path)`, and the one
// `chosen` is marked. `fileIcon` draws beside a file, `badge(entry)` after its name, `empty` is
// said when there is nothing to list.
export function FolderBrowser({ folder, onFile, chosen = null, fileIcon: FileIcon = null, badge = null, empty = "no subfolders here", className = "" }) {
  const { path, setPath, parent, entries, browse } = folder;
  return html`<div class="browse-bar">
      <${TextField} bare label="path" title="type or paste a path, then press Enter"
        value=${path} placeholder="paste a path…"
        onInput=${(e) => setPath(e.currentTarget.value)} onEnter=${(e) => browse(e.currentTarget.value)} />
      <button class="btn tonal" title="up one folder" disabled=${parent == null} onClick=${() => browse(parent)}>
        <${IconArrowUp} size=${14} /> up
      </button>
    </div>
    <ul class=${"browse-list" + (className ? " " + className : "")}>
      ${entries.map((entry) => {
        const dir = entry.kind !== "file";
        return html`<li key=${entry.path} class=${!dir && chosen === entry.path ? "on" : ""}>
          <button onClick=${() => (dir ? browse(entry.path) : onFile(entry.path))}>
            ${dir ? html`<${IconFolder} size=${14} />` : FileIcon && html`<${FileIcon} size=${14} />`} ${entry.name}
            ${badge && badge(entry)}
          </button>
        </li>`;
      })}
    </ul>
    ${entries.length === 0 && html`<p class="hint">${empty}</p>`}`;
}
