"use strict";

// The one way to choose pictures from what the workbench holds. Every picker is this body in a
// different place: PickerDialog around it (a modal, with the pane beside the grid that reads the
// prompt of the picture pointed at) or PickerInline (in a drawer or a step, no dialog). It brings
// the same pieces everywhere: where the pictures are (renders, library, frame sets, a file from
// disk) as tabs, the filter bar, the tile (ImageTile pick), the S / M / L size, the enlarge view,
// and the pane. A picker only says what it wants: single or several in click order, which
// pictures are refused, and what a click does. It only picks; the caller holds the choice.
//
// An item is its record with two fields added: `from` (render, library or frameset) and `key`
// (sources.js keyOf), because a render's id and a library entry's id can be the same string.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Tabs } from "../ui/tabs.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import * as api from "../lib/api.js";
import { Lightbox } from "./lightbox.js";
import { NO_SCOPE, ScopeBar, applyScope, groupByRun, isScoped, pipelinesOf, runLabel, runsOf } from "./gallery_scope.js";
import { ImageTile } from "./imagetile.js";
import { PickDetail, usePointed } from "./pickdetail.js";
import { keyOf, sourceOf } from "./sources.js";
import { Thumb, thumbRef } from "./thumb.js";
import { TileSize, tileClass, useTileSize } from "./tilesize.js";
import { bytesText, dayText, folderName, plural, sizeText } from "../lib/format.js";
import { ShowMenu } from "./show_menu.js";
import { useShown } from "../lib/show_parts.js";
import { EmptyState, Loading } from "../ui/empty.js";
import { IconImage } from "../ui/icons.js";
import { applyFilter, FilterBar, FilterNoMatch, NO_FILTER } from "./filter_bar.js";

const NO_KEPT = new Set();
const TABS = { renders: ["renders", "render"], library: ["assets", "library"], frameset: ["frame sets", "frameset"], disk: ["from disk", null] };


// ---- what there is to choose from ----------------------------------------------------------------

const ofRenders = (list) => list.map((raw) => ({ ...raw, from: "render", key: keyOf({ kind: "render", id: raw.id }) }));
// Newest saved first.
const ofLibrary = (list) => [...list].sort((a, b) => String(b.created || "").localeCompare(String(a.created || ""))).map((raw) => ({ ...raw, from: "library", key: keyOf({ kind: "library", id: raw.id }) }));
const ofSets = (projects) => projects.flatMap((p) => p.sets.map((set) => ({
  from: "frameset", id: set.name, project: p.path, group: p.label, count: set.count, starred: false, prompt: "", label: set.name,
  key: keyOf({ kind: "frameset", ref: set.name, project: p.path }),
})));

// The pictures of each place the picker offers. A caller that already holds a list (the generate step's
// renders, the catalog's live library) passes it in `given`, and it is used instead of asking again.
// Each is null until it has loaded.
export function usePictures(places, given = {}) {
  const [data, setData] = useState({ renders: null, library: null, frameset: null });
  useEffect(() => {
    const set = (key, value) => setData((now) => ({ ...now, [key]: value }));
    if (places.includes("renders") && !given.renders) api.generate.images().then((d) => set("renders", ofRenders(d.images))).catch(() => set("renders", []));
    if (places.includes("library") && !given.library) api.library.list().then((d) => set("library", ofLibrary(d.entries.filter((e) => e.exists !== false)))).catch(() => set("library", []));
    if (places.includes("frameset")) api.catalog.framesets().then((d) => set("frameset", ofSets(d.projects))).catch(() => set("frameset", []));
  }, []);
  return {
    renders: given.renders ? ofRenders(given.renders) : data.renders,
    library: given.library ? ofLibrary(given.library) : data.library,
    frameset: data.frameset,
  };
}

// ---- a file from disk -----------------------------------------------------------------------------

// Every image file a drop or a paste carries, in the order given; `imageFileOf` is the first.
export const imageFilesOf = (event) => [...((event.clipboardData || event.dataTransfer)?.files || [])].filter((f) => f.type.startsWith("image/"));
const imageFileOf = (event) => imageFilesOf(event)[0];
// Whether a drag carries files at all (their types are hidden until the drop).
export const dragsFiles = (event) => [...(event.dataTransfer?.types || [])].includes("Files");

// A DataURL's base64 part, with a preview for a strip. Rejects with a sentence.
export function readImageFile(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve({ name: file.name || "pasted.png", data: String(reader.result).split(",")[1], preview: reader.result });
    reader.onerror = () => reject(new Error("the file could not be read"));
    reader.readAsDataURL(file);
  });
}

// Where files may be dropped: `over` while a drag of files is above it.
/**
 * @param {(files: File[]) => void} onFiles
 * @param {boolean} [disabled]
 * @returns {[boolean, { onDragOver: (e: DragEvent) => void, onDragLeave: (e: DragEvent) => void, onDrop: (e: DragEvent) => void }]}
 */
export function useFileDrop(onFiles, disabled) {
  const [over, setOver] = useState(false);
  const handlers = {
    onDragOver: (e) => {
      if (disabled || !dragsFiles(e)) return;
      e.preventDefault();
      e.stopPropagation();
      setOver(true);
    },
    onDragLeave: (e) => { if (!e.currentTarget.contains(e.relatedTarget)) setOver(false); },
    onDrop: (e) => {
      if (disabled || !dragsFiles(e)) return;
      e.preventDefault();
      e.stopPropagation();
      setOver(false);
      const files = imageFilesOf(e);
      if (files.length) onFiles(files);
    },
  };
  return [over, handlers];
}

// `multi`: a picker that picks several takes every file dropped or chosen, in order, one onTake each.
function Disk({ onTake, multi }) {
  const fileInput = useRef(null);
  const take = (files) => (multi ? files : files.slice(0, 1)).forEach((file) => onTake(file));
  const [, drop] = useFileDrop(take);
  return html`<div class="pkr-drop" ...${drop}>
    <strong>${multi ? "drop images here" : "drop an image here"}</strong>
    <span class="hint">or paste ${multi ? "them" : "one"}, up to 12 MB ${multi ? "each" : ""}</span>
    <button type="button" class="btn tonal" onClick=${() => fileInput.current.click()}>choose files…</button>
    <input ref=${fileInput} type="file" accept="image/*" multiple=${multi} hidden aria-label=${multi ? "choose image files" : "choose an image file"}
      onChange=${(e) => { take([...e.currentTarget.files]); e.currentTarget.value = ""; }} />
    <span class="hint">A file from disk is used once and is not remembered.</span>
  </div>`;
}

// ---- grouping -------------------------------------------------------------------------------------

// Renders sit under their runs, newest first; a library is one list, or its starred first; frame sets
// sit under their project. A group is {id, title, hint, items}.
function groupsOf(tab, shown, starredFirst) {
  if (tab === "renders") {
    return groupByRun(shown).map((g) => ({
      id: g.id || "none", title: g.id ? runLabel(g.id) : "other renders",
      hint: `${[...g.pipelines].join(", ") || "unknown pipeline"} · ${plural(g.items.length, "image")}`, items: g.items,
    }));
  }
  if (tab === "frameset") {
    const by = new Map();
    for (const item of shown) by.set(item.group, [...(by.get(item.group) || []), item]);
    return [...by].map(([title, items]) => ({ id: title, title, hint: String(items.length), items }));
  }
  const starred = starredFirst ? shown.filter((i) => i.starred) : [];
  if (starred.length === 0) return [{ id: "all", title: null, items: shown }];
  return [{ id: "starred", title: "Starred", hint: `${starred.length} · the ones you starred in assets`, items: starred },
    { id: "rest", title: "Everything else", hint: String(shown.length - starred.length), items: shown.filter((i) => !i.starred) }].filter((g) => g.items.length > 0);
}

// A render is told by its seed; a picture added to the gallery from disk has none and goes by its name.
const captionOf = (img) => (img.from === "render" && img.seed != null ? "seed " + img.seed : img.label || img.project || folderName(img.file) || img.id);
const subOf = (img) => (img.from === "frameset" ? `${plural(img.count, "frame")}`
  : img.from === "library" && img.kind && img.kind !== "still" ? img.kind : "");
export const nameOf = (img) => img.label || img.prompt || folderName(img.file) || img.id;
// What a tile says, by the pickers' parts (show…, settings › gallery): the first word is the
// caption, the rest its small line.
const wordsOf = (img, on) => {
  const said = [
    on.has("title") && captionOf(img),
    on.has("seed") && img.seed != null && "seed " + img.seed,
    on.has("kind") && (subOf(img) || img.kind),
    on.has("date") && img.created != null && dayText(img.created),
    on.has("size") && sizeText(img.width, img.height),
    on.has("file_size") && img.file_size != null && bytesText(img.file_size),
    on.has("pipeline") && img.params && img.params.workflow,
    on.has("tab") && img.tab && "tab " + img.tab,
  ].filter(Boolean);
  return [...new Set(said)];
};

// ---- the body --------------------------------------------------------------------------------------
//
//   places       which tabs, in order: "renders", "library", "frameset", "disk"
//   given        lists the caller already holds ({renders, library}), instead of asking the server
//   keep(item)   false hides an item (an animation is not a picture)
//   refuse(item) a reason, and the tile is greyed and cannot be chosen
//   chosen       the keys chosen, in order; `multi` numbers them
//   onClick(item, event)   a click on a tile; onUse(item) a double click or Enter, for pickers that
//                          choose first and use after
//   detail       the pane beside the grid, reading the prompt of the picture pointed at
//   starredFirst the library tab leads with its starred
//   recent(tab, items)     items to offer again above the grid
//   onTake(file) a file from disk; onMark(item, change) the enlarge view may star a library entry
//   place        where the S / M / L size is remembered (a dialog and an inline picker differ)
//   bar          extra controls at the end of the tab row
//   inline       in a drawer or a step instead of a dialog: the grid scrolls in a short box
//   custom       more places the caller fills: {id: {label, items}}, items as the picker's own
//                (`from`, `id`, `key`), null while they load
//   side         the places as a side list on the left instead of tabs (references canvas B2):
//                ids, and {head} for a group's head
//   first        the place to open on, when not the first of `places`
//   aside        a column on the right (what is picked)
export function PickerBody({
  places, given, keep = null, refuse = null, chosen = [], multi = false, onClick, onUse = null, detail = true,
  starredFirst = false, recent = null, onTake = null, onMark, useLabel, heading, place = "picker", bar = null, inline = false, empty = {},
  custom = {}, side = null, first = null, aside = null,
}) {
  const held = usePictures(places, given);
  const pictures = { ...held, ...Object.fromEntries(Object.entries(custom).map(([id, c]) => [id, c.items])) };
  const labelOf = (id) => custom[id]?.label || TABS[id][0];
  const [tab, setTab] = useState(first || places[0]);
  const touched = useRef(false);
  const [filter, setFilter] = useState(NO_FILTER);
  const [scope, setScope] = useState(NO_SCOPE);
  const [open, setOpen] = useState(null);
  const [size, setSize] = useTileSize(place, "global");
  const parts = useShown("tiles", "pickers").on;
  const everything = Object.values(pictures).flat().filter(Boolean);
  const pointed = usePointed(everything);

  // Open on whichever place has something, unless the person already chose.
  useEffect(() => {
    if (touched.current || first) return;
    const loaded = places.filter((p) => p !== "disk" && pictures[p] !== null);
    if (loaded.length === places.filter((p) => p !== "disk").length) {
      const first = loaded.find((p) => pictures[p].length > 0);
      if (first && pictures[places[0]].length === 0) setTab(first);
    }
  }, [pictures.renders, pictures.library, pictures.frameset]);

  const choose = (id) => { touched.current = true; setTab(id); setFilter(NO_FILTER); setScope(NO_SCOPE); setOpen(null); };
  const all = (tab === "disk" ? [] : pictures[tab] || []).filter((i) => !keep || keep(i));
  const narrowed = tab === "renders" ? applyScope(all, scope, NO_KEPT) : all;
  const shown = applyFilter(narrowed, filter);
  const groups = groupsOf(tab, shown, starredFirst);
  const flat = groups.flatMap((g) => g.items);
  const loading = tab !== "disk" && pictures[tab] === null;
  const counted = (id) => (pictures[id] ? ` ${pictures[id].filter((i) => !keep || keep(i)).length}` : "");
  const viewed = open === null ? [] : flat.map((i) => ({ ...i, src: sourceOf(i.from).imageUrl(thumbRef(i)), entryId: i.from === "library" ? i.id : undefined }));
  const click = (item, event) => { pointed.clicked(item.key); onClick(item, event, flat); };
  const lead = recent && tab !== "disk" ? recent(tab, all) : [];

  const tile = (img) => {
    const at = chosen.indexOf(img.key);
    const why = refuse ? refuse(img) : null;
    const words = wordsOf(img, parts);
    return html`<${ImageTile} pick key=${img.key} thumb=${html`<${Thumb} item=${thumbRef(img)} w=${320} alt=${img.prompt || ""} />`}
      caption=${words[0] || ""} sub=${words.slice(1).join(" · ")} on=${at >= 0} order=${multi && at >= 0 ? at + 1 : null}
      refused=${why} starred=${!!img.starred && parts.has("marks")} title=${img.prompt || nameOf(img)}
      label=${why ? `${nameOf(img)}: ${why}` : `${nameOf(img)}${img.starred ? ", starred" : ""}${at >= 0 ? (multi ? `, chosen ${at + 1}` : ", chosen") : ""}`}
      onClick=${(e) => click(img, e)} onDblClick=${onUse ? () => onUse(img) : undefined}
      onEnlarge=${() => setOpen(flat.indexOf(img))} pointer=${pointed.handlers(img.key)} />`;
  };

  const tabs = !side && places.length > 1 && html`<${Tabs} className="pkr-tabs" label="where the pictures are" value=${tab} onChange=${choose}
    tabs=${places.map((id) => [id, html`${labelOf(id)} <span class="mono">${counted(id)}</span>`])} />`;
  const sideList = side && html`<nav class="pkr-side" aria-label="where the pictures are">
    <${Tabs} vertical label="where the pictures are" value=${tab} onChange=${choose}
      tabs=${side.map((s) => (typeof s === "object" ? s.head : [s, html`<span class="set-nav-it"><span class="set-nav-name">${labelOf(s)}</span>
        <span class="mono hint">${counted(s).trim()}</span></span>`]))} />
  </nav>`;

  const body = html`<div class=${"pkr " + tileClass(size) + (inline ? " inline" : "") + (side ? " sided" : "")}
      onPaste=${onTake ? (e) => { const f = imageFileOf(e); if (f) { e.preventDefault(); onTake(f); } } : undefined}
      onKeyDown=${onUse ? (e) => { if (e.key === "Enter" && pointed.shown && e.target.closest(".ptile-pick")) { e.preventDefault(); onUse(pointed.shown); } } : undefined}>
    <div class="pkr-top">
      ${tabs}
      <span class="grow"></span>
      ${bar}
      <${ShowMenu} place="pickers" />
      <${TileSize} value=${size} onChange=${setSize} />
    </div>
    ${tab === "disk" ? html`<${Disk} onTake=${onTake} multi=${multi} />` : html`
      ${all.length > 0 && html`<${FilterBar} items=${narrowed} filter=${filter} onChange=${setFilter} shown=${shown.length} searchable=${true} />
        ${tab === "renders" && (pipelinesOf(all).length > 1 || runsOf(all, NO_KEPT).length > 1) && html`<${ScopeBar} images=${all} kept=${NO_KEPT} scope=${scope} onChange=${setScope} showKept=${false} />`}`}
      ${lead.length > 0 && html`<div class="pkr-recent"><span class="hint">used before</span>
        ${lead.map((img) => html`<${ImageTile} pick mini key=${img.key} on=${chosen.includes(img.key)}
          label=${"use again: " + nameOf(img)} title=${img.prompt || nameOf(img)} thumb=${html`<${Thumb} item=${thumbRef(img)} w=${120} />`}
          onClick=${(e) => click(img, e)} onDblClick=${onUse ? () => onUse(img) : undefined} />`)}</div>`}
      <div class="pkr-main">
        <div class="pkr-scroll">
          ${loading ? html`<${Loading} inline>reading the pictures…<//>`
            : all.length === 0 ? html`<${EmptyState} inline icon=${IconImage} title=${empty[tab] || "nothing here yet"} />`
            : shown.length === 0 ? html`<${FilterNoMatch} filter=${filter} total=${all.length} narrowing=${isScoped(scope)}
                onClear=${() => { setFilter(NO_FILTER); setScope(NO_SCOPE); }} />`
            : groups.map((group) => html`<section key=${group.id}>
                ${group.title && html`<div class="pkr-grp">${group.title}${group.hint && html` <span class="hint">${group.hint}</span>`}</div>`}
                <div class="pkr-grid">${group.items.map(tile)}</div>
              </section>`)}
        </div>
        ${detail && tab !== "disk" && html`<${PickDetail} img=${pointed.shown} />`}
      </div>`}
    ${open !== null && viewed.length > 0 && html`<${Lightbox} items=${viewed} index=${Math.min(open, viewed.length - 1)}
      onIndex=${setOpen} onClose=${() => setOpen(null)} heading=${heading} place="pickers"
      onMark=${onMark && viewed.every((i) => i.entryId) ? onMark : undefined}
      onUse=${onUse ? (item) => { setOpen(null); onUse(flat.find((i) => i.key === item.key)); } : undefined} useLabel=${useLabel} />`}
  </div>`;
  return side || aside ? html`<div class="pkr-cols">${sideList}${body}${aside}</div>` : body;
}

// ---- the shells ------------------------------------------------------------------------------------

// Inline, the body is used as it is (`inline`). A modal around a body: the header, the body, and a footer the picker fills (what is chosen, the
// keys, cancel and use). `className` and `scrimClass` reach the Dialog for the pickers stacked on another.
export function PickerDialog({ title, label, hint, onClose, footer, children, className = "", scrimClass = "" }) {
  return html`<${Dialog} size="large" label=${label || title} className=${"picker " + className} scrimClass=${scrimClass} onClose=${onClose}>
    <${DialogHeader} title=${html`${title}${hint && html` <span class="hint">${hint}</span>`}`} onClose=${onClose} />
    <div class="dialog-body picker-body">${children}</div>
    ${footer && html`<div class="dialog-footer picker-foot">${footer}</div>`}
  </${Dialog}>`;
}
