"use strict";

// "Export": where a chosen set of images goes. A zip to download, a copy into a
// folder on this computer, or (when the caller can) on to the build half. It
// chooses and reports; the caller does the work and says what happened.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useBanner } from "../ui/banner.js";
import { IconArrowUp, IconFolder, IconX } from "../ui/icons.js";
import * as api from "../lib/api.js";

const WAYS = [
  { id: "zip", title: "Download a zip", body: "The images and a manifest.json with prompt, seed, star and tags." },
  { id: "folder", title: "Copy to a folder", body: "The same files and manifest, written to a folder on this computer." },
  { id: "build", title: "Send to the build half", body: "Makes a frame set and opens pick, like “build sprites”." },
];

// A folder chooser inside the dialog: the path to type, and a list to walk.
function FolderField({ value, onChange }) {
  const showBanner = useBanner();
  const [open, setOpen] = useState(false);
  const [parent, setParent] = useState(null);
  const [entries, setEntries] = useState([]);

  const browse = (target) =>
    api.browse(target || undefined, "folder")
      .then((payload) => {
        onChange(payload.path || "");
        setParent(payload.parent);
        setEntries(payload.entries);
      })
      .catch((e) => showBanner(e, true));

  return html`<div class="exp-folder">
    <label class="field"><span>folder</span>
      <div class="browse-bar">
        <input class="select text" value=${value} placeholder="paste a path, or browse"
          onInput=${(e) => onChange(e.currentTarget.value)} />
        <button type="button" class="btn tonal" aria-expanded=${open}
          onClick=${() => { if (!open) browse(value || undefined); setOpen(!open); }}>browse…</button>
      </div></label>
    ${open && html`<div class="exp-browse">
      <button type="button" class="btn text small" disabled=${parent == null} onClick=${() => browse(parent)}>
        <${IconArrowUp} size=${13} /> up</button>
      <ul class="browse-list">
        ${entries.map((entry) => html`<li key=${entry.path}><button type="button" onClick=${() => browse(entry.path)}>
          <${IconFolder} size=${14} /> ${entry.name}</button></li>`)}
      </ul>
      ${entries.length === 0 && html`<p class="hint">no subfolders here</p>`}
    </div>`}
    <span class="hint">A folder that does not exist is made. A file already there keeps its name and the
      new one gets a number, so exporting twice loses nothing.</span>
  </div>`;
}

export function ExportDialog({ count, onClose, onZip, onFolder, onBuild }) {
  const [way, setWay] = useState("zip");
  const [folder, setFolder] = useState("");
  const [busy, setBusy] = useState(false);
  const ways = WAYS.filter((w) => w.id !== "build" || onBuild);

  useEffect(() => {
    const onKey = (event) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const go = () => {
    setBusy(true);
    // Each way closes the dialog itself on success (or the caller does, for build);
    // on failure it stays open with the banner, so the folder typed is not lost.
    const done = way === "zip" ? onZip() : way === "folder" ? onFolder(folder) : onBuild();
    Promise.resolve(done).then((ok) => ok !== false && onClose()).finally(() => setBusy(false));
  };

  return html`<div class="dialog-scrim" onClick=${(e) => e.target === e.currentTarget && onClose()}>
    <div class="dialog" role="dialog" aria-label=${`export ${count} images`}>
      <div class="dialog-header">
        <span>export ${count} image${count === 1 ? "" : "s"}</span>
        <button class="icon-btn" title="close" aria-label="close" onClick=${onClose}><${IconX} size=${15} /></button>
      </div>
      <div class="dialog-body exp-body">
        <div class="exp-ways" role="radiogroup" aria-label="how to export">
          ${ways.map((w) => html`<button type="button" key=${w.id} role="radio" aria-checked=${way === w.id}
            class=${"exp-way" + (way === w.id ? " on" : "")} onClick=${() => setWay(w.id)}>
            <span class="exp-dot"></span>
            <span><b>${w.title}</b><span class="hint">${w.body}</span></span></button>`)}
        </div>
        ${way === "folder" && html`<${FolderField} value=${folder} onChange=${setFolder} />`}
      </div>
      <div class="dialog-footer">
        <button class="btn tonal" onClick=${onClose}>cancel</button>
        <button class="btn filled" disabled=${busy || (way === "folder" && !folder.trim())} onClick=${go}>
          ${way === "zip" ? "download zip" : way === "folder" ? "copy to folder" : "send to build"}</button>
      </div>
    </div>
  </div>`;
}
