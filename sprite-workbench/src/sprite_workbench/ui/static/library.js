"use strict";

// The library page: a sortable, filterable gallery of what pack and
// animate have actually saved -- fetched once from /gallery.json, then
// sorted and filtered entirely client-side over that small list. Clicking
// a tile previews it; "open project" is a separate, explicit step back
// into the workflow.

import { useEffect, useState } from "./vendor/hooks.module.js";
import { folderName, html } from "./html.js";
import { getJson, postJson } from "./api.js";
import { Select, TextField, useBanner } from "./components.js";
import {
  IconArrowUpDown,
  IconExternalLink,
  IconSearch,
  IconTrash,
  IconX,
} from "./icons.js";

const SORTS = ["date saved", "name", "dimensions / count", "format / size"];
const KINDS = ["all", "sheet", "gif", "apng", "webp"];

function formatBytes(n) {
  if (n < 1024) return n + " B";
  if (n < 1024 * 1024) return (n / 1024).toFixed(0) + " KB";
  return (n / 1024 / 1024).toFixed(1) + " MB";
}

function formatDate(iso, full = false) {
  const date = new Date(iso);
  return full
    ? date.toLocaleString()
    : date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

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
        src=${"/gallery/thumb/" + entry.id + "?w=200"}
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
        <img src=${"/gallery/frame/" + entry.id} alt=${entry.project_label} />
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
        <button class="btn filled" onClick=${onOpenProject}>
          open project <${IconExternalLink} size=${13} />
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
  const [showBanner, banner] = useBanner();

  const refresh = () =>
    getJson("/gallery.json")
      .then((data) => setEntries(data.entries))
      .catch((error) => showBanner(String(error), true));

  useEffect(() => {
    refresh();
  }, []);

  const remove = (id) => {
    postJson("/gallery/remove", { id })
      .then(() => {
        setPreview(null);
        refresh();
      })
      .catch((error) => showBanner(String(error), true));
  };

  const visible = entries ? sortEntries(filterEntries(entries, kind, query), sortBy) : [];

  return html`<div class="stage">
    <div class="stage-head">
      <span class="stage-title">library</span>
      <span class="count">finished sprite sheets and animations, ready to use</span>
    </div>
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
    ${banner}
  </div>`;
}
