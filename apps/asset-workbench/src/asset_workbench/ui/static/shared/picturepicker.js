"use strict";

// Choose one picture to work from: a render held in the project, an image kept in
// the library, or a file from disk. Unlike imagepicker.js, which is a bare grid for
// a short list, this is for picking out one of hundreds, so it brings the review
// stage's search, filters and run grouping, the enlarge view, and the pictures
// used last time. It only picks: the caller holds the choice (onPick) and decides
// when it is final (onUse).

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useBanner } from "../ui/banner.js";
import { IconExpand, IconStar } from "../ui/icons.js";
import { Lightbox } from "./lightbox.js";
import { FilterBar, NO_FILTER, NoMatch, applyFilter } from "./marks.js";
import { NO_SCOPE, ScopeBar, applyScope, groupByRun, isScoped, pipelineOf, pipelinesOf, runLabel, runOf, runsOf } from "./gallery_scope.js";
import { isPicture } from "./pipeline_kind.js";
import * as api from "../lib/api.js";

const TABS = [["renders", "renders"], ["library", "library"], ["disk", "from disk"]];
const RECENT_KEY = "asset-workbench.picture-picker.recent";
const RECENT_MAX = 6;
const NO_KEPT = new Set();

const baseName = (path) => String(path || "").split(/[\\/]/).pop();

// Browser storage can be missing or throw (a private window), and the row is a
// convenience, so any failure just means nothing is remembered.
function readRecent() {
  try {
    const list = JSON.parse(localStorage.getItem(RECENT_KEY) || "[]");
    return Array.isArray(list) ? list.filter((r) => r && typeof r.id === "string" && (r.kind === "render" || r.kind === "library")) : [];
  } catch (e) {
    return [];
  }
}

// Called by the caller once a picture has actually been used, not when it was only looked at.
export function rememberPicture(picked) {
  if (!picked || (picked.kind !== "render" && picked.kind !== "library")) return;
  try {
    const rest = readRecent().filter((r) => !(r.kind === picked.kind && r.id === picked.id));
    localStorage.setItem(RECENT_KEY, JSON.stringify([{ kind: picked.kind, id: picked.id }, ...rest].slice(0, RECENT_MAX)));
  } catch (e) {
    /* nothing remembered */
  }
}

// A DataURL's base64 part, with a preview for the strip. Rejects with a sentence.
function readFile(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve({ name: file.name || "pasted.png", data: String(reader.result).split(",")[1], preview: reader.result });
    reader.onerror = () => reject(new Error("the file could not be read"));
    reader.readAsDataURL(file);
  });
}

function pickOf(kind, img) {
  if (kind === "render") {
    const detail = ["renders", pipelineOf(img), runLabel(runOf(img)), img.seed != null ? "seed " + img.seed : null].filter(Boolean);
    return { kind, id: img.id, name: baseName(img.file) || img.id, detail: detail.join(" · "), preview: api.generate.thumbUrl(img.id, 200) };
  }
  const made = img.created ? new Date(img.created).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }) : null;
  return { kind, id: img.id, name: baseName(img.file) || img.id, detail: ["library", img.project, made].filter(Boolean).join(" · "), preview: api.library.thumbUrl(img.id, 200) };
}

function Tile({ img, kind, picked, caption, onPick, onUse, onEnlarge }) {
  const thumb = kind === "render" ? api.generate.thumbUrl : api.library.thumbUrl;
  const on = !!picked && picked.kind === kind && picked.id === img.id;
  return html`<div class="pk-tile">
    <button type="button" class=${"picker-tile" + (on ? " on" : "")} aria-pressed=${on}
      title=${img.prompt || baseName(img.file)}
      onClick=${() => onPick(pickOf(kind, img))}
      onDblClick=${() => onUse(pickOf(kind, img))}
      onKeyDown=${(e) => { if (e.key === " ") { e.preventDefault(); onEnlarge(); } }}
      onKeyUp=${(e) => { if (e.key === " ") e.preventDefault(); }}>
      <img src=${thumb(img.id, 320)} alt=${img.prompt || "image"} loading="lazy" />
    </button>
    ${img.starred && html`<span class="pk-star" title="starred"><${IconStar} size=${12} filled=${true} /></span>`}
    <button type="button" class="pk-zoom" aria-label="enlarge" title="enlarge (space)" onClick=${onEnlarge}>
      <${IconExpand} size=${13} /></button>
    <div class="pk-cap"><span>${caption}</span>${img.kind && img.kind !== "still" && html`<span>${img.kind}</span>`}</div>
  </div>`;
}

function Disk({ onTake }) {
  const fileInput = useRef(null);
  const imageOf = (event) => [...((event.clipboardData || event.dataTransfer)?.files || [])].find((f) => f.type.startsWith("image/"));
  return html`<div class="pk-drop" onDragOver=${(e) => e.preventDefault()}
      onDrop=${(e) => { e.preventDefault(); onTake(imageOf(e)); }}>
    <strong>Drop an image here</strong>
    <span class="hint">or paste one, up to 12 MB</span>
    <button type="button" class="btn tonal" onClick=${() => fileInput.current.click()}>Browse</button>
    <input ref=${fileInput} type="file" accept="image/*" hidden aria-label="choose an image file"
      onChange=${(e) => { onTake(e.currentTarget.files[0]); e.currentTarget.value = ""; }} />
    <span class="hint">A file from disk is used once and is not remembered.</span>
  </div>`;
}

export function PicturePicker({ picked, onPick, onUse }) {
  const showBanner = useBanner();
  const [tab, setTab] = useState("renders");
  const touched = useRef(false);
  const [renders, setRenders] = useState(null);
  const [library, setLibrary] = useState(null);
  const [filter, setFilter] = useState(NO_FILTER);
  const [scope, setScope] = useState(NO_SCOPE);
  const [open, setOpen] = useState(null);

  useEffect(() => {
    // Only pictures: a clip or a track is not something the workflow can load as one.
    api.generate.images().then((d) => setRenders(d.images.filter(isPicture))).catch(() => setRenders([]));
    // Sheets are fine to describe; an animation is not a single picture the workflow can load.
    api.library.list().then((d) => setLibrary(d.entries
      .filter((e) => e.exists !== false && e.kind !== "animation" && isPicture(e))
      .sort((a, b) => String(b.created || "").localeCompare(String(a.created || ""))))).catch(() => setLibrary([]));
  }, []);
  // Open on whichever side has something, unless the user already chose.
  useEffect(() => {
    if (!touched.current && renders && library && renders.length === 0 && library.length > 0) setTab("library");
  }, [renders, library]);

  const choose = (id) => { touched.current = true; setTab(id); setFilter(NO_FILTER); setScope(NO_SCOPE); setOpen(null); };
  const take = (file) => {
    if (!file) return;
    readFile(file).then((f) => onUse({ kind: "upload", name: f.name, data: f.data, preview: f.preview, detail: "from disk" }))
      .catch((e) => showBanner(e, true));
  };
  const imageOf = (event) => [...((event.clipboardData || event.dataTransfer)?.files || [])].find((f) => f.type.startsWith("image/"));

  const kind = tab === "renders" ? "render" : "library";
  const all = (tab === "renders" ? renders : library) || [];
  const narrowed = tab === "renders" ? applyScope(all, scope, NO_KEPT) : all;
  const shown = applyFilter(narrowed, filter);
  // Renders sit under their runs, newest first. The library is one list, newest saved first.
  const groups = tab === "renders" ? groupByRun(shown) : [{ id: null, items: shown, pipelines: new Set(), flat: true }];
  const ordered = groups.flatMap((g) => g.items);
  const caption = (img) => (kind === "render" ? "seed " + img.seed : img.label || img.project || "");

  const byId = new Map(all.map((img) => [img.id, img]));
  const recent = tab === "disk" ? [] : readRecent().filter((r) => r.kind === kind && byId.has(r.id)).map((r) => byId.get(r.id));

  const lightboxItems = open === null ? [] : ordered.map((img) => ({
    ...img,
    src: kind === "render" ? api.generate.imageUrl(img.id) : api.library.imageUrl(img.id),
  }));
  const use = (item) => { onUse(pickOf(kind, item)); setOpen(null); };

  return html`<div class="pk" onPaste=${(e) => { const f = imageOf(e); if (f) { e.preventDefault(); take(f); } }}>
    <div class="fseg pk-tabs" role="tablist" aria-label="where the picture is">
      ${TABS.map(([id, text]) => html`<button type="button" role="tab" key=${id} aria-selected=${tab === id}
        class=${tab === id ? "on" : ""} onClick=${() => choose(id)}>${text}${id === "renders" && renders ? html` <span class="mono">${renders.length}</span>`
          : id === "library" && library ? html` <span class="mono">${library.length}</span>` : ""}</button>`)}
    </div>
    ${tab === "disk" ? html`<${Disk} onTake=${take} />` : html`
      ${all.length > 0 && html`<${FilterBar} items=${narrowed} filter=${filter} onChange=${setFilter} shown=${shown.length} searchable=${true} />
        ${tab === "renders" && (pipelinesOf(all).length > 1 || runsOf(all, NO_KEPT).length > 1) && html`<${ScopeBar} images=${all} kept=${NO_KEPT} scope=${scope} onChange=${setScope} showKept=${false} />`}`}
      ${recent.length > 0 && html`<div class="pk-recent"><span class="hint">used before</span>
        ${recent.map((img) => html`<button type="button" key=${img.id} aria-label=${"use again: " + (baseName(img.file) || img.id)}
          class=${"picker-tile" + (picked && picked.kind === kind && picked.id === img.id ? " on" : "")}
          title=${img.prompt || baseName(img.file)} onClick=${() => onPick(pickOf(kind, img))} onDblClick=${() => onUse(pickOf(kind, img))}>
          <img src=${kind === "render" ? api.generate.thumbUrl(img.id, 120) : api.library.thumbUrl(img.id, 120)} alt="" loading="lazy" /></button>`)}
      </div>`}
      <div class="pk-scroll">
        ${all.length === 0
          ? html`<p class="hint">${(tab === "renders" ? renders : library) === null ? "loading…"
              : tab === "renders" ? "no renders held in this project yet; render something, or pick from the library"
              : "the library is empty; keep some renders in the review step first"}</p>`
          : shown.length === 0
          ? html`<${NoMatch} filter=${filter} total=${all.length} narrowing=${isScoped(scope)}
              onClear=${() => { setFilter(NO_FILTER); setScope(NO_SCOPE); }} />`
          : groups.map((group) => html`<section key=${group.id || "none"}>
              ${!group.flat && html`<div class="pk-run">${group.id ? runLabel(group.id) : "other renders"}
                <span class="hint">${[...group.pipelines].join(", ") || "unknown pipeline"} · ${group.items.length} image${group.items.length === 1 ? "" : "s"}</span></div>`}
              <div class="picker-grid pk-grid">
                ${group.items.map((img) => html`<${Tile} key=${img.id} img=${img} kind=${kind} picked=${picked}
                  caption=${caption(img)} onPick=${onPick} onUse=${onUse}
                  onEnlarge=${() => setOpen(ordered.indexOf(img))} />`)}
              </div>
            </section>`)}
      </div>`}
    ${open !== null && lightboxItems.length > 0 && html`<${Lightbox} items=${lightboxItems}
      index=${Math.min(open, lightboxItems.length - 1)} onIndex=${setOpen} onClose=${() => setOpen(null)} onUse=${use} />`}
  </div>`;
}
