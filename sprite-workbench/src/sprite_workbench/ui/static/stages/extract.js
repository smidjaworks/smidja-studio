"use strict";

// The extract stage: the only place a project begins. Two explicit modes,
// not one combined list where the choice was implicit in what you clicked
// -- "from video" (decode frames first) and "open folder" (frames already
// exist). Both browse the same tree in the left card; the right card holds
// what was chosen and the one action that opens it.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../html.js";
import { folderName } from "../format.js";
import * as api from "../api.js";
import { useBanner } from "../banner.js";
import { useProgress } from "../progress.js";
import { StageHead } from "../chrome.js";
import { NumberField, TextField } from "../components.js";
import { IconArrowUp, IconFilm, IconFolder } from "../icons.js";

export function ExtractStage({ onExtracted }) {
  const [mode, setMode] = useState("video"); // "video" | "folder"
  const [path, setPath] = useState("");
  const [parent, setParent] = useState(null);
  const [entries, setEntries] = useState([]);
  const [video, setVideo] = useState(null);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [maxFrames, setMaxFrames] = useState("");
  const [busy, setBusy] = useState(false);
  const showBanner = useBanner();
  const track = useProgress();

  const browse = (target) => {
    api
      .browse(target || undefined)
      .then((payload) => {
        setPath(payload.path || "");
        setParent(payload.parent);
        setEntries(payload.entries);
        setVideo(null);
      })
      .catch((error) => showBanner(error, true));
  };

  useEffect(() => browse(), []);

  const switchMode = (next) => {
    setMode(next);
    setVideo(null);
    setStart("");
    setEnd("");
    setMaxFrames("");
  };

  // Both actions end the same way: the folder is added to the projects
  // list, opened -- under the bar, since every frame is measured -- and its
  // chain state handed up with the new entry's id.
  const addAndOpen = (folder) =>
    track("measuring frames", (pid) => api.projects.openPath(folder, undefined, pid))
      .then(([data, id]) => onExtracted(data, id));

  const openFolder = () => {
    setBusy(true);
    addAndOpen(path).catch((error) => {
      showBanner(error, true);
      setBusy(false);
    });
  };

  const extractAndOpen = () => {
    setBusy(true);
    const body = {
      video,
      start: start === "" ? null : Number(start),
      end: end === "" ? null : Number(end),
      max_frames: maxFrames === "" ? null : Number(maxFrames),
    };
    track("decoding video", (pid) => api.extract(body, pid))
      .then((result) => addAndOpen(result.output))
      .catch((error) => {
        showBanner(error, true);
        setBusy(false);
      });
  };

  // Open-folder mode is only about finding a directory; video files
  // would be a dead end to click there, so they're left out of the list.
  const visible = entries.filter((entry) => mode === "video" || entry.kind !== "video");

  return html`<div class="stage">
    <${StageHead} title="extract">
      <div class="view-switch">
        <button
          class=${"opt" + (mode === "video" ? " on" : "")}
          onClick=${() => switchMode("video")}
        >
          from video
        </button>
        <button
          class=${"opt" + (mode === "folder" ? " on" : "")}
          onClick=${() => switchMode("folder")}
        >
          open folder
        </button>
      </div>
    <//>
    <div class="cards">
      <div
        class="card wide"
        onKeyDown=${(event) => {
          if (event.key === "Enter" && event.target.tagName === "INPUT") browse(path);
        }}
      >
        <div class="card-label">browse</div>
        <div class="browse-bar">
          <${TextField}
            label=""
            title="type or paste a path, then press Enter"
            value=${path}
            placeholder="paste a path…"
            onInput=${(event) => setPath(event.target.value)}
          />
          <button class="btn tonal" title="up one folder" disabled=${parent == null}
                  onClick=${() => browse(parent)}>
            <${IconArrowUp} size=${14} /> up
          </button>
        </div>
        <ul class="browse-list">
          ${visible.map(
            (entry) => html`<li key=${entry.path}>
              <button
                class=${entry.path === video ? "selected" : ""}
                onClick=${() =>
                  entry.kind === "video" ? setVideo(entry.path) : browse(entry.path)}
              >
                <${entry.kind === "video" ? IconFilm : IconFolder} size=${14} />
                ${entry.name}
              </button>
            </li>`
          )}
        </ul>
        ${visible.length === 0 &&
        html`<p class="hint">
          ${mode === "video" ? "no subfolders or videos here" : "no subfolders here"}
        </p>`}
      </div>

      ${mode === "video"
        ? html`<div class="card">
            <div class="card-label">source video</div>
            ${video
              ? html`<div class="path" title=${video}>${folderName(video)}</div>`
              : html`<div class="path placeholder">choose a video on the left</div>`}
            <p class="hint">
              frames are written to a new "frames" folder next to the video
            </p>
            <div class="fields">
              <${NumberField}
                label="start (s)"
                value=${start}
                placeholder="0"
                onInput=${(event) => setStart(event.target.value)}
              />
              <${NumberField}
                label="end (s)"
                value=${end}
                placeholder="end"
                onInput=${(event) => setEnd(event.target.value)}
              />
              <${NumberField}
                label="max frames"
                value=${maxFrames}
                placeholder="all"
                onInput=${(event) => setMaxFrames(event.target.value)}
              />
            </div>
            <button class="btn filled" disabled=${!video || busy} onClick=${extractAndOpen}>
              ${busy ? "extracting…" : "extract & open"}
            </button>
          </div>`
        : html`<div class="card">
            <div class="card-label">frames folder</div>
            ${path
              ? html`<div class="path" title=${path}>${path}</div>`
              : html`<div class="path placeholder">choose a folder on the left</div>`}
            <p class="hint">
              the folder's images become the project's frames, in natural order
            </p>
            <button class="btn filled" disabled=${!path || busy} onClick=${openFolder}>
              ${busy ? "opening…" : "open folder"}
            </button>
          </div>`}
    </div>
  </div>`;
}

// The extract step of a project that is already open: nothing to do here
// but see where the frames came from. Another source means another
// project, which the "+" tab starts.
export function SourceStage({ state, onNewProject }) {
  return html`<div class="stage">
    <${StageHead} title="extract" count=${`${state.stages.pick.count} frames on disk`} />
    <div class="cards">
      <div class="card solo">
        <div class="card-label">frames folder</div>
        <div class="path" title=${state.input}>${state.input}</div>
        <p class="hint">
          this project's saves land under ${state.output_root}
        </p>
        <button class="btn tonal" onClick=${onNewProject}>
          start another project from a video or folder
        </button>
      </div>
    </div>
  </div>`;
}
