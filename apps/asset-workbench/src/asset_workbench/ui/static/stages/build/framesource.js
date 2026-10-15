"use strict";

// "Import frames": a frame set made from files instead of renders, so the build
// half works on its own. A folder of images is copied in (natural order); a
// video is decoded into frames. Both land in the same frame-set folder the
// renders do, and the pick page opens on it. Given a rendered clip (`render`, from
// the gallery's build sprites), the sheet decodes that clip: there is nothing to
// browse, and the set is named after its prompt.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { useBanner } from "../../ui/banner.js";
import { IconArrowUp, IconFolder, IconX } from "../../ui/icons.js";
import { clock, useJob, useProgress } from "../../state/progress.js";
import * as api from "../../lib/api.js";
import { usePref } from "../../lib/prefs.js";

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

// "cheerful-idle-loop" from a clip's prompt, so its set has a name worth keeping.
function clipName(render) {
  const words = (render.prompt || "").toLowerCase().match(/[a-z0-9]+/g) || [];
  return words.slice(0, 3).join("-") || "clip";
}

function number(text) {
  if (text === "" || text == null) return null;
  const value = Number(text);
  return Number.isFinite(value) ? value : null;
}

export function ImportSheet({ source: first = "folder", sets: given, render = null, onDone, onClose }) {
  const showBanner = useBanner();
  const [source, setSource] = useState(render ? "video" : first);
  // The build page knows the sets; the gallery does not, so the sheet asks.
  const [listed, setListed] = useState(null);
  useEffect(() => {
    if (given) return;
    api.build.sets().then((d) => setListed(new Set(d.sets.map((s) => s.name)))).catch(() => setListed(new Set()));
  }, []);
  const sets = given || listed || new Set();
  const [path, setPath] = useState("");
  const [chosen, setChosen] = useState("");
  const [parent, setParent] = useState(null);
  const [entries, setEntries] = useState([]);
  const [name, setName] = useState("");
  const [named, setNamed] = useState(false);
  const [mode, setMode] = useState("new");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  // The frame cap is remembered; the range belongs to one video.
  const [cap, setCap] = usePref("import.max_frames", "", { valid: (c) => typeof c === "string" });
  const [busy, setBusy] = useState(false);
  const kind = SOURCES.find((s) => s.id === source);
  const track = useProgress();
  // The decode's progress card shows here, so the global strip steps aside.
  const { job, cancel } = useJob("import");
  // Only the newest listing counts: an older one landing late would put the path
  // back. Typing counts too, so a listing in flight never wipes what was typed.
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

  const opened = useRef(true);
  useEffect(() => {
    setChosen("");
    const opening = opened.current;
    opened.current = false;
    if ((opening && latest.current > 0) || render) return;
    browse();
  }, [source]);

  // A folder is chosen by being open; a video by being clicked.
  const target = render ? render.id : source === "folder" ? path : chosen;
  const suggested = render ? clipName(render) : leafName(target);
  const shownName = named ? name : suggested;
  const clean = shownName.trim();
  const taken = sets.has(clean);
  const blocked = busy || !target || !clean || (taken && mode === "new");

  const run = () => {
    setBusy(true);
    const body = {
      source, name: clean, mode, start: number(start), end: number(end), max_frames: number(cap),
      ...(render ? { render_id: render.id } : { path: target }),
    };
    const request = source === "video"
      ? track("decoding video", (id) => api.build.importFrames(body, id), { stage: "import" })
      : api.build.importFrames(body);
    request
      .then((result) => {
        if (result.cancelled) {
          showBanner("stopped: nothing was added");
          setBusy(false);
        } else onDone(result);
      })
      .catch((error) => { showBanner(error, true); setBusy(false); });
  };

  return html`<div class="dialog-scrim" onClick=${(e) => e.target === e.currentTarget && !busy && onClose()}>
    <div class="dialog wide" role="dialog" aria-label="import frames">
      <div class="dialog-header">
        <span>${render ? "extract frames from the clip" : "import frames"}</span>
        <button class="icon-btn" aria-label="close" disabled=${busy} onClick=${onClose}><${IconX} size=${15} /></button>
      </div>
      <div class="dialog-body handoff">
        <div class="handoff-main">
          ${render ? html`<div class="handoff-field">
            <span class="card-label">from the clip</span>
            <div class="import-clip">
              <img alt="" src=${api.generate.thumbUrl(render.id, 160)} />
              <div class="handoff-frame-text">
                <span class="hint" title=${render.prompt}>${render.prompt || "no prompt recorded"}</span>
                ${render.seed != null && html`<span class="mono hint">seed ${render.seed}</span>`}
              </div>
            </div>
            <span class="hint">${kind.hint}</span>
          </div>` : html`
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
                onInput=${(e) => { latest.current += 1; setPath(e.currentTarget.value); }}
                onKeyDown=${(e) => e.key === "Enter" && browse(e.currentTarget.value)} />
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
          `}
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
          ${!render && html`<div class="path" title=${target}>${target || (source === "video" ? "choose a video" : "open the folder to use")}</div>`}
        </div>
      </div>
      ${job && job.running && html`<div class="import-job" role="status">
        <div class="import-job-row"><span class="jdot"></span><b>${job.label}</b><span class="grow"></span>
          <span class="mono">${clock(job.elapsed_ms)}</span></div>
        <div class="rl-bar" role="progressbar" aria-label=${job.label}>
          <span class=${job.total ? "" : "indeterminate"}
            style=${job.total ? `width: ${Math.min(100, Math.round((100 * job.done) / job.total))}%` : null}></span>
        </div>
        <div class="import-job-row hint"><span>${job.done}${job.total ? ` of up to ${job.total}` : ""} frames kept</span></div>
      </div>`}
      <div class="dialog-footer">
        <span class="hint grow">${job && job.running
          ? "nothing is added to the project until the decode finishes"
          : taken && mode === "new" ? "that name is taken: pick add or replace, or another name" : ""}</span>
        ${job && job.running
          ? html`<button class="btn tonal" disabled=${job.cancelling} onClick=${cancel}>${job.cancelling ? "stopping…" : "stop"}</button>`
          : html`<button class="btn tonal" disabled=${busy} onClick=${onClose}>cancel</button>`}
        <button class="btn filled" disabled=${blocked} onClick=${run}>${busy ? "importing…" : "import"}</button>
      </div>
    </div>
  </div>`;
}
