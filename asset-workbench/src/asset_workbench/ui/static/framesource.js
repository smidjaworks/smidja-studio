"use strict";

// "Import frames": a frame set made from files instead of renders, so the build
// half works on its own. A folder of images is copied in (natural order); a
// video is decoded into frames. Both land in the same frame-set folder the
// renders do, and the pick page opens on it.

import { useEffect, useRef, useState } from "./vendor/hooks.module.js";
import { html } from "./html.js";
import { useBanner } from "./banner.js";
import { IconArrowUp, IconFolder, IconX } from "./icons.js";
import * as api from "./api.js";

const SOURCES = [
  { id: "folder", label: "a folder of images", pick: "folder", hint: "every image in it, in natural order (frame_2 before frame_10)" },
  { id: "video", label: "a video", pick: "video", hint: "decoded into frames; set a range or a cap to keep it small" },
];
const MODES = [
  { id: "new", label: "new set" },
  { id: "add", label: "add to it" },
  { id: "replace", label: "replace it" },
];

function leafName(path) {
  const parts = (path || "").split(/[\\/]+/).filter(Boolean);
  const leaf = parts[parts.length - 1] || "";
  return leaf.replace(/\.[A-Za-z0-9]{2,4}$/, "").replace(/[^A-Za-z0-9 _.-]+/g, "-").replace(/^[^A-Za-z0-9]+/, "");
}

function number(text) {
  if (text === "" || text == null) return null;
  const value = Number(text);
  return Number.isFinite(value) ? value : null;
}

export function ImportSheet({ source: first = "folder", sets, onDone, onClose }) {
  const showBanner = useBanner();
  const [source, setSource] = useState(first);
  const [path, setPath] = useState("");
  const [chosen, setChosen] = useState("");
  const [parent, setParent] = useState(null);
  const [entries, setEntries] = useState([]);
  const [name, setName] = useState("");
  const [named, setNamed] = useState(false);
  const [mode, setMode] = useState("new");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [cap, setCap] = useState("");
  const [busy, setBusy] = useState(false);
  const kind = SOURCES.find((s) => s.id === source);
  // Only the newest listing counts: an older one landing late would put the path back.
  const latest = useRef(0);

  const browse = (target) => {
    const mine = ++latest.current;
    return api
      .browse(target || undefined, kind.pick)
      .then((payload) => {
        if (mine !== latest.current) return;
        setPath(payload.path || "");
        setParent(payload.parent);
        setEntries(payload.entries);
      })
      .catch((error) => showBanner(error, true));
  };

  useEffect(() => { setChosen(""); browse(); }, [source]);

  // A folder is chosen by being open; a video by being clicked.
  const target = source === "folder" ? path : chosen;
  const suggested = leafName(target);
  const shownName = named ? name : suggested;
  const clean = shownName.trim();
  const taken = sets.has(clean);
  const blocked = busy || !target || !clean || (taken && mode === "new");

  const run = () => {
    setBusy(true);
    api.build
      .importFrames({
        source, path: target, name: clean, mode,
        start: number(start), end: number(end), max_frames: number(cap),
      })
      .then((result) => onDone(result))
      .catch((error) => { showBanner(error, true); setBusy(false); });
  };

  return html`<div class="dialog-scrim" onClick=${(e) => e.target === e.currentTarget && !busy && onClose()}>
    <div class="dialog wide" role="dialog" aria-label="import frames">
      <div class="dialog-header">
        <span>import frames</span>
        <button class="icon-btn" aria-label="close" disabled=${busy} onClick=${onClose}><${IconX} size=${15} /></button>
      </div>
      <div class="dialog-body handoff">
        <div class="handoff-main">
          <div class="handoff-field">
            <span class="card-label">from</span>
            <div class="handoff-choices">
              ${SOURCES.map((s) => html`<button key=${s.id} class=${"fchip" + (source === s.id ? " on" : "")}
                aria-pressed=${source === s.id} onClick=${() => setSource(s.id)}>${s.label}</button>`)}
            </div>
            <span class="hint">${kind.hint}</span>
          </div>
          <div class="browse-bar">
            <input class="select text" aria-label="path" value=${path} placeholder="paste a path…"
              onInput=${(e) => setPath(e.currentTarget.value)}
              onKeyDown=${(e) => e.key === "Enter" && browse(path)} />
            <button class="btn tonal" disabled=${parent == null} onClick=${() => browse(parent)}>
              <${IconArrowUp} size=${14} /> up
            </button>
          </div>
          <ul class="browse-list import-list">
            ${entries.map((entry) => html`<li key=${entry.path}
              class=${entry.kind === "file" && chosen === entry.path ? "on" : ""}>
              <button onClick=${() => (entry.kind === "dir" ? browse(entry.path) : setChosen(entry.path))}>
                ${entry.kind === "dir" ? html`<${IconFolder} size=${14} />` : null} ${entry.name}
              </button>
            </li>`)}
          </ul>
          ${entries.length === 0 && html`<p class="hint">${source === "video" ? "no videos or subfolders here" : "no subfolders here"}</p>`}
        </div>
        <div class="handoff-side">
          <div class="handoff-field">
            <span class="card-label">frame set name
              <span class=${"handoff-free" + (taken ? " taken" : "")}>${clean ? (taken ? "taken" : "free") : ""}</span></span>
            <input class="select text" aria-label="frame set name" value=${shownName}
              onInput=${(e) => { setName(e.currentTarget.value); setNamed(true); }} />
          </div>
          <div class="handoff-field">
            <span class="card-label">if the name is taken</span>
            <div class="handoff-choices">
              ${MODES.map((m) => html`<button key=${m.id} class=${"fchip" + (mode === m.id ? " on" : "")}
                aria-pressed=${mode === m.id} onClick=${() => setMode(m.id)}>${m.label}</button>`)}
            </div>
          </div>
          ${source === "video" && html`<div class="handoff-field">
            <span class="card-label">range (optional)</span>
            <div class="handoff-choices">
              <input class="select text" style="width:84px" aria-label="start seconds" placeholder="start s"
                value=${start} onInput=${(e) => setStart(e.currentTarget.value)} />
              <input class="select text" style="width:84px" aria-label="end seconds" placeholder="end s"
                value=${end} onInput=${(e) => setEnd(e.currentTarget.value)} />
              <input class="select text" style="width:96px" aria-label="max frames" placeholder="max frames"
                value=${cap} onInput=${(e) => setCap(e.currentTarget.value)} />
            </div>
          </div>`}
          <div class="path" title=${target}>${target || (source === "video" ? "choose a video" : "open the folder to use")}</div>
        </div>
      </div>
      <div class="dialog-footer">
        <span class="hint grow">${taken && mode === "new" ? "that name is taken: pick add or replace, or another name" : ""}</span>
        <button class="btn tonal" disabled=${busy} onClick=${onClose}>cancel</button>
        <button class="btn filled" disabled=${blocked} onClick=${run}>${busy ? "importing…" : "import"}</button>
      </div>
    </div>
  </div>`;
}
