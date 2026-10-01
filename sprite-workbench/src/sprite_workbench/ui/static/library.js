"use strict";

// The library page: a sortable, filterable gallery of what pack and
// animate have actually saved -- fetched once from /gallery.json, then
// sorted and filtered entirely client-side over that small list. Clicking
// a tile previews it; "open project" is a separate, explicit step back
// into the workflow. The gear beside the search field opens the settings:
// where the library folder is, where output lands, whether a browser tab
// opens.

import { useEffect, useState } from "./vendor/hooks.module.js";
import { html } from "./html.js";
import { folderName, formatBytes, formatDate } from "./format.js";
import * as api from "./api.js";
import { useBanner } from "./banner.js";
import { StageHead } from "./chrome.js";
import { Check, Select, TextField } from "./components.js";
import {
  IconArrowUpDown,
  IconArrowUp,
  IconExternalLink,
  IconFolder,
  IconGear,
  IconSearch,
  IconTrash,
  IconX,
} from "./icons.js";

const SORTS = ["date saved", "name", "dimensions / count", "format / size"];
const KINDS = ["all", "sheet", "gif", "apng", "webp"];

function sortEntries(entries, sortBy) {
  const sorted = [...entries];
  if (sortBy === "name") {
    sorted.sort((a, b) => a.project_label.localeCompare(b.project_label));
  } else if (sortBy === "dimensions / count") {
    sorted.sort(
      (a, b) => b.width * b.height - a.width * a.height || b.count - a.count
    );
  } else if (sortBy === "format / size") {
    sorted.sort((a, b) => a.kind.localeCompare(b.kind) || b.file_size - a.file_size);
  } else {
    sorted.sort((a, b) => b.created.localeCompare(a.created));
  }
  return sorted;
}

function filterEntries(entries, kind, query) {
  const q = query.trim().toLowerCase();
  return entries.filter((entry) => {
    if (kind !== "all" && entry.kind !== kind) return false;
    if (!q) return true;
    return (
      entry.project_label.toLowerCase().includes(q) ||
      folderName(entry.file).toLowerCase().includes(q)
    );
  });
}

function GalleryTile({ entry, onOpen }) {
  return html`<button
    class=${"gallery-tile" + (entry.exists ? "" : " missing")}
    disabled=${!entry.exists}
    onClick=${onOpen}
  >
    <span class="thumb">
      <span class="kind-badge tag-label">${entry.exists ? entry.kind : "missing"}</span>
      ${entry.exists &&
      html`<img
        loading="lazy"
        alt=${entry.project_label}
        src=${api.gallery.thumbUrl(entry.id, 200)}
      />`}
    </span>
    <span class="cap">
      <span class="name">${entry.project_label}</span>
      <span class="meta">
        <span>${entry.width}×${entry.height}</span>
        <span>${formatBytes(entry.file_size)}</span>
      </span>
      <span class="meta">
        <span>${entry.count} ${entry.kind === "sheet" ? "sprites" : "frames"}</span>
        <span>${formatDate(entry.created)}</span>
      </span>
    </span>
  </button>`;
}

function GalleryPreview({ entry, onClose, onRemove, onOpenProject }) {
  const [busy, setBusy] = useState(false);

  // Opening measures every frame the first time, so lock the button and
  // relabel it while it runs. On success the library unmounts, so busy is
  // only cleared when the open fails and the dialog stays put.
  const open = () => {
    setBusy(true);
    Promise.resolve(onOpenProject()).catch(() => setBusy(false));
  };

  useEffect(() => {
    const onKey = (event) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  return html`<div
    class="dialog-scrim"
    onClick=${(event) => {
      if (event.target === event.currentTarget) onClose();
    }}
  >
    <div class="dialog gallery-preview">
      <div class="dialog-header">
        <span>${folderName(entry.file)}</span>
        <button class="icon-btn" title="close" onClick=${onClose}>
          <${IconX} size=${16} />
        </button>
      </div>
      <div class="preview-art">
        <img src=${api.gallery.frameUrl(entry.id)} alt=${entry.project_label} />
      </div>
      <div class="dialog-body meta-table">
        <div class="meta-row"><span>format</span><span>${entry.kind}</span></div>
        <div class="meta-row">
          <span>size</span><span>${entry.width}×${entry.height}</span>
        </div>
        <div class="meta-row">
          <span>${entry.kind === "sheet" ? "sprites" : "frames"}</span>
          <span>${entry.count}</span>
        </div>
        <div class="meta-row">
          <span>file size</span><span>${formatBytes(entry.file_size)}</span>
        </div>
        <div class="meta-row">
          <span>saved</span><span>${formatDate(entry.created, true)}</span>
        </div>
        <div class="meta-row">
          <span>project</span><span>${entry.project_label}</span>
        </div>
      </div>
      <div class="dialog-footer">
        <button class="btn text" onClick=${onRemove}>
          <${IconTrash} size=${13} /> remove
        </button>
        <span class="grow"></span>
        <button class="btn filled" disabled=${busy} onClick=${open}>
          ${busy ? "opening…" : html`open project <${IconExternalLink} size=${13} />`}
        </button>
      </div>
    </div>
  </div>`;
}

function SettingsDialog({ onClose, onSaved }) {
  const [libraryPath, setLibraryPath] = useState(null);
  const [outputRoot, setOutputRoot] = useState("");
  const [openBrowser, setOpenBrowser] = useState(true);
  const [folders, setFolders] = useState(null); // null: not browsing
  const [parent, setParent] = useState(null);
  const showBanner = useBanner();

  useEffect(() => {
    api.settings
      .read()
      .then((data) => {
        setLibraryPath(data.library_path || "");
        setOutputRoot(data.default_output_root);
        setOpenBrowser(data.open_browser);
      })
      .catch((error) => showBanner(error, true));
  }, []);

  // The same folder tree the extract step browses, folded into the dialog:
  // browse around, click a folder to aim the library at it.
  const browse = (target) => {
    api
      .browse(target || undefined)
      .then((payload) => {
        setFolders(payload.entries.filter((entry) => entry.kind !== "video"));
        setParent(payload.parent);
        setLibraryPath(payload.path || "");
      })
      .catch((error) => showBanner(error, true));
  };

  const save = () => {
    api.settings
      .update({
        library_path: libraryPath.trim() === "" ? null : libraryPath.trim(),
        default_output_root: outputRoot,
        open_browser: openBrowser,
      })
      .then(() => {
        showBanner("settings saved");
        onSaved();
        onClose();
      })
      .catch((error) => showBanner(error, true));
  };

  return html`<div
    class="dialog-scrim"
    onClick=${(event) => {
      if (event.target === event.currentTarget) onClose();
    }}
  >
    <div class="dialog settings-dialog">
      <div class="dialog-header">
        <span>settings</span>
        <button class="icon-btn" title="close" onClick=${onClose}>
          <${IconX} size=${16} />
        </button>
      </div>
      <div class="dialog-body">
        ${folders === null
          ? html`<div class="field">
              <div class="card-label">library folder</div>
              <div class="browse-bar">
                <${TextField}
                  label=""
                  title="where finished sheets and animations are collected; empty for no library"
                  value=${libraryPath ?? ""}
                  placeholder="no library — saves stay in the project"
                  onInput=${(event) => setLibraryPath(event.target.value)}
                />
                <button class="btn tonal" onClick=${() => browse(libraryPath || undefined)}>
                  <${IconFolder} size=${14} /> browse
                </button>
              </div>
              <p class="hint">
                sheets and animations are copied here as
                <code>sheets/</code> and <code>anims/</code> when they are
                saved, and the library index travels with the folder
              </p>
            </div>`
          : html`<div class="field">
              <div class="card-label">library folder — walk into the one you want</div>
              <div class="browse-bar">
                <${TextField}
                  label=""
                  title="type or paste a path, then press Browse"
                  value=${libraryPath}
                  placeholder="paste a path…"
                  onInput=${(event) => setLibraryPath(event.target.value)}
                />
                <button class="btn tonal" title="up one folder" disabled=${parent == null}
                        onClick=${() => browse(parent)}>
                  <${IconArrowUp} size=${14} /> up
                </button>
                <button class="btn text" onClick=${() => setFolders(null)}>done</button>
              </div>
              <ul class="browse-list">
                ${folders.map(
                  (entry) => html`<li key=${entry.path}>
                    <button
                      class=${entry.path === libraryPath ? "selected" : ""}
                      title=${entry.path}
                      onClick=${() => browse(entry.path)}
                    >
                      <${IconFolder} size=${14} />
                      ${entry.name}
                    </button>
                  </li>`
                )}
              </ul>
            </div>`}
        <div class="field">
          <div class="card-label">default output root</div>
          <${TextField}
            label=""
            title="where a session's writing lands when -o is omitted"
            value=${outputRoot}
            placeholder="out"
            onInput=${(event) => setOutputRoot(event.target.value)}
          />
        </div>
        <div class="field">
          <${Check}
            label="open a browser tab when the command starts"
            checked=${openBrowser}
            onChange=${() => setOpenBrowser(!openBrowser)}
          />
        </div>
      </div>
      <div class="dialog-footer">
        <button class="btn text" onClick=${onClose}>cancel</button>
        <button class="btn filled" disabled=${libraryPath === null} onClick=${save}>
          save
        </button>
      </div>
    </div>
  </div>`;
}

export function LibraryPage({ onOpenProject }) {
  const [entries, setEntries] = useState(null);
  const [sortBy, setSortBy] = useState(SORTS[0]);
  const [kind, setKind] = useState("all");
  const [query, setQuery] = useState("");
  const [preview, setPreview] = useState(null);
  const [showSettings, setShowSettings] = useState(false);
  const showBanner = useBanner();

  const refresh = () =>
    api.gallery
      .list()
      .then((data) => setEntries(data.entries))
      .catch((error) => showBanner(error, true));

  useEffect(() => {
    refresh();
  }, []);

  const remove = (id) => {
    api.gallery
      .remove(id)
      .then(() => {
        setPreview(null);
        refresh();
      })
      .catch((error) => showBanner(error, true));
  };

  const visible = entries ? sortEntries(filterEntries(entries, kind, query), sortBy) : [];

  return html`<div class="stage">
    <${StageHead} title="library" count="finished sprite sheets and animations, ready to use" />
    <div class="knobs">
      <${IconArrowUpDown} size=${13} />
      <${Select}
        label="sort"
        title="how the gallery is ordered"
        value=${sortBy}
        options=${SORTS}
        onChange=${(event) => setSortBy(event.currentTarget.value)}
      />
      <${Select}
        label="format"
        title="filter by kind"
        value=${kind}
        options=${KINDS}
        onChange=${(event) => setKind(event.currentTarget.value)}
      />
      <span class="grow"></span>
      <${IconSearch} size=${13} />
      <${TextField}
        label=""
        title="filter by project or file name"
        value=${query}
        placeholder="search…"
        onInput=${(event) => setQuery(event.currentTarget.value)}
      />
      <button
        class="icon-btn"
        title="workbench settings"
        onClick=${() => setShowSettings(true)}
      >
        <${IconGear} size=${15} />
      </button>
    </div>
    ${entries === null
      ? html`<div class="empty">loading…</div>`
      : entries.length === 0
      ? html`<div class="empty">
          nothing saved yet — pack or animate something and save it
        </div>`
      : visible.length === 0
      ? html`<div class="empty">nothing matches</div>`
      : html`<div class="gallery-grid">
          ${visible.map(
            (entry) => html`<${GalleryTile}
              key=${entry.id}
              entry=${entry}
              onOpen=${() => setPreview(entry)}
            />`
          )}
        </div>`}
    ${preview &&
    html`<${GalleryPreview}
      entry=${preview}
      onClose=${() => setPreview(null)}
      onRemove=${() => remove(preview.id)}
      onOpenProject=${() => onOpenProject(preview)}
    />`}
    ${showSettings &&
    html`<${SettingsDialog}
      onClose=${() => setShowSettings(false)}
      onSaved=${refresh}
    />`}
  </div>`;
}
