"use strict";

// The extract stage: the only place a project begins. Two explicit modes,
// not one combined list where the choice was implicit in what you clicked
// -- "extract from video" (decode frames first) and "select folder"
// (frames already exist). Both browse the same tree; only what's shown
// and what the primary action does differs.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../html.js";
import { getJson, postJson } from "../api.js";
import { NumberField, TextField, useBanner } from "../components.js";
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
  const [banner, showBanner] = useBanner();

  const browse = (target) => {
    getJson("/browse" + (target ? "?path=" + encodeURIComponent(target) : ""))
      .then((payload) => {
        setPath(payload.path || "");
        setParent(payload.parent);
        setEntries(payload.entries);
        setVideo(null);
      })
      .catch((error) => showBanner(String(error), true));
  };

  useEffect(() => browse(), []);

  const switchMode = (next) => {
    setMode(next);
    setVideo(null);
    setStart("");
    setEnd("");
    setMaxFrames("");
  };

  const openFolder = () => {
    setBusy(true);
    postJson("/projects/add", { path })
      .then((entry) => postJson("/projects/open", { id: entry.id }))
      .then((data) => onExtracted(data))
      .catch((error) => {
        showBanner(String(error), true);
        setBusy(false);
      });
  };

  const extractAndOpen = () => {
    setBusy(true);
    postJson("/extract", {
      video,
      start: start === "" ? null : Number(start),
      end: end === "" ? null : Number(end),
      max_frames: maxFrames === "" ? null : Number(maxFrames),
    })
      .then((result) => postJson("/projects/add", { path: result.output }))
      .then((entry) => postJson("/projects/open", { id: entry.id }))
      .then((data) => onExtracted(data))
      .catch((error) => {
        showBanner(String(error), true);
        setBusy(false);
      });
  };

  // Select-folder mode is only about finding a directory; video files
  // would be a dead end to click there, so they're left out of the list.
  const visible = entries.filter((entry) => mode === "video" || entry.kind !== "video");

  return html`<div class="stage">
    <div class="row">
      <span class="title">extract</span>
      <div class="view-switch">
        <button
          class=${"opt" + (mode === "video" ? " on" : "")}
          onClick=${() => switchMode("video")}
        >
          extract from video
        </button>
        <button
          class=${"opt" + (mode === "folder" ? " on" : "")}
          onClick=${() => switchMode("folder")}
        >
          select folder
        </button>
      </div>
      ${path && html`<span class="subtitle" title=${path}>${path}</span>`}
      <span class="grow"></span>
      <button class="btn text" disabled=${parent == null} onClick=${() => browse(parent)}>
        <${IconArrowUp} size=${14} /> up
      </button>
      ${mode === "video"
        ? html`<button class="btn filled" disabled=${!video || busy} onClick=${extractAndOpen}>
            extract &amp; open
          </button>`
        : html`<button class="btn filled" disabled=${!path || busy} onClick=${openFolder}>
            open
          </button>`}
    </div>
    <div
      class="extract-panel"
      onKeyDown=${(event) => {
        if (event.key === "Enter") browse(path);
      }}
    >
      <${TextField}
        label=""
        title="type or paste a path, then press Enter"
        value=${path}
        placeholder="paste a path…"
        onInput=${(event) => setPath(event.target.value)}
      />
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
      ${mode === "video" && video &&
      html`<div class="extract-form">
        <p class="note">
          extracting frames from this video into a new "frames" folder next to it
        </p>
        <div class="row">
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
      </div>`}
      ${visible.length === 0 &&
      html`<p class="hint">
        ${mode === "video" ? "no subfolders or videos here" : "no subfolders here"}
      </p>`}
    </div>
    ${banner}
  </div>`;
}
