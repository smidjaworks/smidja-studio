"use strict";

// The library view: every image saved out of any project, in one place. It sits
// outside the project's steps, so it opens with no project loaded. Search, sort
// and a project pick narrow the list first; the star and tag filter, the bulk
// bar and the viewer then work on what is left, as they do in the gallery.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useProgressive } from "../lib/hooks.js";
import { dropHashParam, hashParams, setHashParams, useHashParam } from "../lib/route.js";
import { useBanner } from "../ui/banner.js";
import { IconArrowRight, IconX } from "../ui/icons.js";
import { Lightbox } from "../shared/lightbox.js";
import { OpenIn } from "../shared/open_in.js";
import { History } from "../shared/history.js";
import { ImageTile } from "../shared/imagetile.js";
import { KeyHints, QueryInput, SelectBox as Dropdown, TextField } from "../ui/components.js";
import { useGridCursor } from "../lib/gridcursor.js";
import { filterLibrary } from "../lib/library_query.js";
import { Marks, NO_FILTER, NoMatch, tagCounts as tagCountsOf, tagsOf, useMarked } from "../shared/marks.js";
import { saveBlob } from "../lib/download.js";
import { ExportDialog } from "../shared/exportdialog.js";
import { ConfirmDialog } from "../shared/confirm.js";
import * as api from "../lib/api.js";
import { Chip, ChipGroup } from "../ui/chip.js";
import { Thumb, libraryRef } from "../shared/thumb.js";
import { TILE_SIZE_KEYS, TileSize, tileClass, tileSizeKey, useTileSize } from "../shared/tilesize.js";

const PAGE = 120;
const QUERY_KEYS = ["tag", "project", "kind", "starred", "missing"];
// A value as a search term spells it: quoted when it holds a space.
const term = (key, value) => `${key}:${/\s/.test(value) ? `"${value}"` : value}`;

const SORTS = [
  { id: "newest", label: "newest first" },
  { id: "oldest", label: "oldest first" },
  { id: "starred", label: "starred first" },
];

// What the keys do, under the grid; a click opens the lineage drawer rather than selecting.
const KEYS = [
  ["← ↑ ↓ →", "move"],
  ["s", "star"],
  ["x", "select"],
  ["del", "remove"],
  ["enter", "details"],
  ["esc", "clear selection"],
  TILE_SIZE_KEYS,
];

// What a tile's caption says of an entry: its size when known, else its seed, else its frames
// or kind. The project, the same on most tiles, is in the caption's tooltip and the drawer.
function tileWhat(entry) {
  if (entry.width) return `${entry.width}×${entry.height}`;
  if (entry.seed != null) return `seed ${entry.seed}`;
  if (entry.count) return `${entry.count} frames`;
  return kindOf(entry);
}

const byCreated = (a, b) => String(b.created || "").localeCompare(String(a.created || ""));

function sorted(list, how) {
  const copy = [...list];
  if (how === "oldest") return copy.sort((a, b) => -byCreated(a, b));
  if (how === "starred") return copy.sort((a, b) => Number(!!b.starred) - Number(!!a.starred) || byCreated(a, b));
  return copy.sort(byCreated);
}

// What a library entry is, for the filter and the badge: stills, clips and tracks are
// the kept renders; sheets and animations come out of the build steps.
const KINDS = [
  { id: "all", label: "all" },
  { id: "still", label: "stills" },
  // Only offered once the library holds one: most libraries are pictures.
  { id: "clip", label: "clips", ifAny: true },
  { id: "track", label: "tracks", ifAny: true },
  { id: "sheet", label: "sheets" },
  { id: "animation", label: "animations" },
];
const kindOf = (entry) => entry.kind || "still";

// The steps an output went through, in words, from the lineage the build saved.
const STEP_WORDS = {
  render: (p) => {
    const seeds = (p.frames || []).map((f) => f.seed).filter((s) => s != null);
    const range = seeds.length ? ` · seeds ${Math.min(...seeds)}${Math.max(...seeds) !== Math.min(...seeds) ? "–" + Math.max(...seeds) : ""}` : "";
    return ["Rendered", `${(p.frames || []).length || "some"} images${range}`];
  },
  build: (p) => ["Frame set", p.set || ""],
  pick: () => ["Picked", "near-duplicates dropped"],
  edit: () => ["Cut out", "background keyed, hand edits baked in"],
  pack: () => ["Packed", "sheet and atlas"],
  animate: () => ["Animated", "timing and loop"],
};

// The right-hand drawer: where this item came from, and ways back to it.
function LineageDrawer({ entry, onClose, onOpenSet, onOpenRenders }) {
  const lineage = entry.provenance;
  const steps = lineage ? (lineage.steps || []).map((s) => (STEP_WORDS[s] ? STEP_WORDS[s](lineage) : [s, ""])) : [];
  const prompt = entry.prompt || (lineage && lineage.frames && lineage.frames[0] && lineage.frames[0].prompt) || "";
  const canOpen = lineage && lineage.project_path && lineage.set;
  return html`<aside class="lib-drawer" aria-label="where this came from">
    <div class="lib-drawer-head">
      <${Thumb} item=${libraryRef(entry.id)} lazy=${false} />
      <div class="lib-drawer-title">
        <b title=${entry.file}>${entry.label || kindOf(entry) || "image"}</b>
        <span class="mono hint">${kindOf(entry)}${entry.count ? ` · ${entry.count} frames` : ""}${
          entry.width ? ` · ${entry.width}×${entry.height}` : ""}</span>
        <span class="hint">${entry.project || ""} · ${savedOn(entry.created)}</span>
      </div>
      <button class="icon-btn" aria-label="close" title="close" onClick=${onClose}><${IconX} size=${14} /></button>
    </div>
    ${prompt && html`<div class="lib-drawer-prompt mono" title=${prompt}>${prompt}</div>`}
    ${entry.origin && html`<${History} key=${entry.id} kind="library" id=${entry.id} />`}
    ${!entry.origin && steps.length > 0 && html`<div class="cap">how it was made</div>
      <ol class="lineage">
        ${steps.map(([title, detail], i) => html`<li key=${i} class=${i < 2 ? "make" : "build"}>
          <span class="lineage-dot"></span><div><b>${title}</b>${detail && html`<span class="mono hint">${detail}</span>`}</div></li>`)}
      </ol>`}
    ${!entry.origin && steps.length === 0 && html`<div class="hint">${kindOf(entry) === "still"
      ? "Kept before history was recorded: its prompt and seed are in the viewer (details)."
      : "Nothing is recorded of how this was made."}</div>`}
    ${canOpen && html`<div class="cap">go back to</div>
      <div class="lib-drawer-actions">
        <button class="btn filled small" onClick=${() => onOpenSet(lineage)}>
          open the frame set <${IconArrowRight} size=${12} /></button>
        <button class="btn tonal small" onClick=${() => onOpenRenders(lineage)}>
          the renders <${IconArrowRight} size=${12} /></button>
      </div>`}
  </aside>`;
}

function savedOn(iso) {
  const when = new Date(iso);
  return Number.isNaN(when.getTime())
    ? ""
    : when.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export function LibraryView({ onOpenSet, onOpenRenders }) {
  const showBanner = useBanner();
  const [entries, setEntries] = useState(null);
  // The filters and the open image are kept in the address (?kind=&q=&project=&sort=&missing=1&item=<id>),
  // so a reload or a pasted link brings the same view back.
  const asked = hashParams();
  const [kind, setKind] = useState(asked.kind || "all");
  const [focus, setFocus] = useState(null); // the entry whose lineage the drawer shows
  const [query, setQuery] = useState(asked.q || "");
  const [project, setProject] = useState(asked.project || "all");
  const [sort, setSort] = useState(asked.sort || "newest");
  // The library belongs to no project, so its tile size is remembered for the whole workbench.
  const [tiles, setTiles] = useTileSize("library", "global");
  const [missingOnly, setMissingOnly] = useState(asked.missing === "1");
  useEffect(() => {
    setHashParams({
      kind: kind === "all" ? null : kind, q: query, project: project === "all" ? null : project,
      sort: sort === "newest" ? null : sort, missing: missingOnly ? "1" : null,
    });
  }, [kind, query, project, sort, missingOnly]);

  const [collections, setCollections] = useState([]);
  const [naming, setNaming] = useState(null); // the name being typed for the collection, or null
  const loadCollections = () =>
    api.library.collections().then((d) => setCollections(d.collections)).catch((e) => showBanner(e, true));
  useEffect(() => { loadCollections(); }, []);

  const [open, setOpenState] = useState(null); // index into what is shown
  const itemParam = useHashParam("item");
  const setOpen = (index) => {
    if (index === null && dropHashParam("item")) return; // the address changes, and the viewer follows it
    setOpenState(index);
    if (index === null) return;
    const id = shown[Math.min(index, shown.length - 1)]?.id;
    setHashParams({ item: id ?? null }, { push: open === null && id != null });
  };
  const [exporting, setExporting] = useState(null); // the entries the export dialog is open for
  const [removing, setRemoving] = useState(null); // the entries the "remove?" question is open for

  const load = () =>
    api.library.list().then((d) => setEntries(d.entries)).catch((e) => { setEntries([]); showBanner(e, true); });
  useEffect(() => { load(); }, []);

  const all = entries || [];
  const projects = [...new Set(all.map((e) => e.project).filter(Boolean))].sort();
  const missing = all.filter((e) => e.exists === false).length;
  const needle = query.trim();

  // The tag counts and the star count follow these picks, so they say what is left.
  const narrowed = sorted(
    filterLibrary(
      all.filter(
        (e) =>
          (kind === "all" || kindOf(e) === kind) &&
          (project === "all" || e.project === project) &&
          (!missingOnly || e.exists === false)
      ),
      needle
    ),
    sort
  );
  const marked = useMarked(narrowed, setEntries, api.library.mark, showBanner);
  const narrowing = kind !== "all" || project !== "all" || missingOnly || needle !== "";
  const clearAll = () => {
    setQuery(""); setKind("all"); setProject("all"); setMissingOnly(false); marked.setFilter(NO_FILTER);
  };
  const kept = collections.find((c) => c.query === needle);
  const countOf = (c) => filterLibrary(all, c.query).length;
  const saveCollection = () =>
    api.library.saveCollection(naming, needle)
      .then((r) => {
        setNaming(null);
        showBanner(r.replaced ? `replaced the collection “${r.collection.name}”` : `saved the collection “${r.collection.name}”`);
        return loadCollections();
      })
      .catch((e) => showBanner(e, true));
  const dropCollection = (c) =>
    api.library.removeCollection(c.id)
      .then(() => setCollections((now) => now.filter((x) => x.id !== c.id)))
      .catch((e) => showBanner(e, true));
  const suggestions = [
    ...tagCountsOf(all).map(([tag, n]) => ({ value: term("tag", tag), label: term("tag", tag), desc: String(n) })),
    ...projects.map((name) => ({ value: term("project", name), label: term("project", name), desc: "" })),
  ];
  const kindCount = (id) => (id === "all" ? all.length : all.filter((e) => kindOf(e) === id).length);
  const focused = focus && all.find((e) => e.id === focus);

  // Out of the library's list only: the files are left where they are.
  const remove = (chosen) => {
    const ids = chosen.map((entry) => entry.id);
    return Promise.all(ids.map((id) => api.library.remove(id)))
      .then(() => {
        marked.deselect(ids);
        if (ids.includes(focus)) setFocus(null);
        showBanner(`removed ${chosen.length} item${chosen.length === 1 ? "" : "s"} from the library`);
        return load().then(() => true);
      })
      .catch((e) => { showBanner(e, true); load(); return false; });
  };


  const noun = (n) => `${n} image${n === 1 ? "" : "s"}`;
  const exportZip = (chosen) =>
    api.library
      .exportZip(chosen.map((entry) => entry.id))
      .then((blob) => {
        saveBlob(blob, "library.zip");
        showBanner(`exported ${noun(chosen.length)} as library.zip`);
        return true;
      })
      .catch((e) => { showBanner(e, true); return false; });
  const exportFolder = (chosen, folder) =>
    api.library
      .exportFolder(chosen.map((entry) => entry.id), folder)
      .then((r) => {
        showBanner(`copied ${noun(r.written)} to ${r.folder}` + (r.renamed ? ` · ${r.renamed} renumbered, the old ones kept` : ""));
        return true;
      })
      .catch((e) => { showBanner(e, true); return false; });

  const shown = marked.shown;
  // Drawn a batch at a time, the next coming as the end is scrolled near.
  const batches = useProgressive(shown.length, PAGE);
  const visible = shown.slice(0, batches.limit);
  const orderKey = shown.map((e) => e.id).join(",");
  const openId = open === null ? null : shown[Math.min(open, shown.length - 1)]?.id ?? null;
  useEffect(() => {
    if (itemParam === openId) return;
    if (itemParam === null) { setOpenState(null); return; }
    const index = shown.findIndex((e) => e.id === itemParam);
    if (index >= 0) setOpenState(index);
  }, [itemParam, orderKey]); // the order too: a re-sort keeps the length but moves the image
  const lightboxItems = open === null ? [] : shown.map((e) => ({ ...e, src: api.library.imageUrl(e.id) }));

  // The keyboard cursor (lib/gridcursor.js). Delete takes the selection when there is one, else
  // the tile under the cursor, else the tile whose drawer is open. Read from a ref set each
  // render, since the listener is put back only after the next paint.
  const chosenNow = useRef([]);
  chosenNow.current = marked.bulk.items.length ? marked.bulk.items : all.filter((e) => e.id === focus);
  const { cursor, gridRef } = useGridCursor({
    count: shown.length, active: open === null && exporting === null && removing === null, batches,
    onEscape: marked.bulk.onClear,
    onKey: (event, at) => {
      if (tileSizeKey(event, tiles, setTiles)) return;
      const entry = at === null ? null : shown[at];
      if (event.key === "Delete" || event.key === "Backspace") {
        const chosen = marked.bulk.items.length ? marked.bulk.items : entry ? [entry] : chosenNow.current;
        if (chosen.length) { event.preventDefault(); setRemoving(chosen); }
        return;
      }
      if (!entry) return;
      const key = event.key.toLowerCase();
      // A focused button already handles Enter itself.
      const onButton = event.target && /^(BUTTON|A)$/.test(event.target.tagName);
      if (key === "s") marked.apply([entry.id], { starred: !entry.starred });
      else if (key === "x") marked.toggleSelected(entry.id);
      else if (key === "enter" && !onButton) setOpen(at);
    },
  });

  return html`<div class="stage library">
    <div class="stage-head">
      <span class="stage-title">library</span>
      <span class="count">${all.length} image${all.length === 1 ? "" : "s"}${projects.length > 0 &&
        ` · ${projects.length} project${projects.length === 1 ? "" : "s"}`}</span>
      <span class="grow"></span>
      <span class="hint">stills, sheets and animations saved from any project</span>
    </div>
    <div class="lib-split">
    <div class="stage-body">
      ${entries === null
        ? html`<div class="muted">loading…</div>`
        : all.length === 0
        ? html`<div class="no-match">
            <div class="no-match-title">nothing saved yet</div>
            <div class="hint">keep images in a project's gallery and press save kept; they land here for
              every project to use</div>
          </div>`
        : html`
          <${ChipGroup} className="lib-kinds" label="kind" value=${kind} onChange=${setKind}
            options=${KINDS.filter((k) => !k.ifAny || kindCount(k.id) > 0 || kind === k.id)
              .map((k) => ({ value: k.id, label: k.label, count: kindCount(k.id) }))} />
          <div class="lib-tools">
            <div class="lib-search">
              <${QueryInput} label="search prompts, tags and projects" value=${query} onChange=${setQuery}
                keys=${QUERY_KEYS} suggestions=${suggestions}
                placeholder="search, or tag:fox starred:yes kind:sheet" />
            </div>
            <div class="lib-pick"><span>project</span>
              <${Dropdown} label="project" value=${project} onChange=${(e) => setProject(e.currentTarget.value)}
                options=${[["all", "all projects"], ...projects.map((p) => [p, p])]} /></div>
            <div class="lib-pick"><span>sort</span>
              <${Dropdown} label="sort" value=${sort} onChange=${(e) => setSort(e.currentTarget.value)}
                options=${SORTS.map((s) => [s.id, s.label])} /></div>
            <div class="lib-pick"><span>size</span><${TileSize} value=${tiles} onChange=${setTiles} /></div>
            ${missing > 0 && html`<${Chip} on=${missingOnly} count=${missing} onClick=${() => setMissingOnly(!missingOnly)}>file missing<//>`}
          </div>
          ${(collections.length > 0 || (needle !== "" && !kept)) && html`<div class="tag-row lib-collections" role="group" aria-label="collections">
            ${collections.map((c) => html`<span class="lib-coll" key=${c.id}>
              <${Chip} on=${c.query === needle} title=${c.query} count=${countOf(c)}
                onClick=${() => setQuery(c.query === needle ? "" : c.query)}>${c.name}<//>
              <button type="button" class="icon-btn" aria-label=${"remove the collection " + c.name}
                title="remove this collection" onClick=${() => dropCollection(c)}><${IconX} size=${10} /></button>
            </span>`)}
            ${needle !== "" && !kept && naming === null && html`<${Chip} onClick=${() => setNaming("")}>+ save as collection<//>`}
          </div>
          ${naming !== null && html`<div class="plib-meta">
            <${TextField} label="name this collection" value=${naming} placeholder="name"
              onInput=${(e) => setNaming(e.currentTarget.value)} />
            <button type="button" class="btn filled small" disabled=${naming.trim() === ""}
              onClick=${saveCollection}>save collection</button>
            <button type="button" class="btn tonal small" onClick=${() => setNaming(null)}>cancel</button>
          </div>`}`}
          <${Marks} marked=${marked} items=${narrowed} onExport=${setExporting}
            onDelete=${setRemoving} deleteLabel="remove" />
          ${shown.length === 0
            ? html`<${NoMatch} filter=${marked.filter} total=${all.length} narrowing=${narrowing}
                onClear=${clearAll} />`
            : html`<div class=${"gallery-grid " + tileClass(tiles)} ref=${gridRef}>
                ${visible.map((entry, at) => html`<${ImageTile} key=${entry.id} item=${entry} at=${at} cursor=${at === cursor}
                  src=${api.library.thumbUrl(entry.id, 320)}
                  className=${"static" + (entry.exists === false ? " missing" : "") + (focus === entry.id ? " focus" : "")}
                  selected=${marked.selected.has(entry.id)}
                  onClick=${() => setFocus(focus === entry.id ? null : entry.id)}
                  badge=${kindOf(entry) !== "still" && html`<span class=${"kind-badge kind-" + kindOf(entry)}>${kindOf(entry)}</span>`}
                  overlay=${entry.exists === false && html`<span class="missing-tag">file missing</span>`}
                  caption=${html`<span class="name mono" title=${entry.project || ""}>${tileWhat(entry)}</span>
                    <span class="mono lib-date">${savedOn(entry.created)}</span>`}
                  onSelect=${() => marked.toggleSelected(entry.id)}
                  onStar=${() => marked.apply([entry.id], { starred: !entry.starred })}
                  onOpen=${() => setOpen(shown.indexOf(entry))} dblOpen=${false}
                  tools=${entry.exists !== false && html`<${OpenIn} target=${{ kind: "library", id: entry.id }} remove=${{ label: "remove", onPick: () => setRemoving([entry]) }} />`}
                  onDelete=${entry.exists === false ? () => setRemoving([entry]) : undefined} deleteLabel="remove" />`)}
              </div>
              ${shown.length > visible.length && html`<div class="lib-more" ref=${batches.sentinelRef}>
                <span class="hint">showing ${visible.length} of ${shown.length}</span>
                <button class="btn tonal" onClick=${batches.more}>
                  show ${Math.min(PAGE, shown.length - visible.length)} more</button>
              </div>`}
              <${KeyHints} keys=${KEYS} />`}`}
    </div>
    ${focused && html`<${LineageDrawer} entry=${focused} onClose=${() => setFocus(null)}
      onOpenSet=${onOpenSet} onOpenRenders=${onOpenRenders} />`}
    </div>
    ${exporting && html`<${ExportDialog} count=${exporting.length} onClose=${() => setExporting(null)}
      onZip=${() => exportZip(exporting)} onFolder=${(folder) => exportFolder(exporting, folder)} />`}
    ${removing && html`<${ConfirmDialog}
      title=${removing.length === 1 ? "remove from the library?" : `remove ${removing.length} items from the library?`}
      body="Only the library's list changes: the files stay where they are on disk."
      action="remove" onConfirm=${() => remove(removing)} onClose=${() => setRemoving(null)} />`}
    ${open !== null && lightboxItems.length > 0 && html`<${Lightbox} items=${lightboxItems}
      index=${Math.min(open, lightboxItems.length - 1)} onIndex=${setOpen} onClose=${() => setOpen(null)}
      onMark=${(item, change) => marked.apply([item.id], change)}
      editorOf=${(item) => ({ kind: "library", id: item.id })}
      historyOf=${(item) => ({ kind: "library", id: item.id,
        empty: item.origin ? undefined : "Kept before history was recorded, so where it came from is not known." })}
      knownTags=${[...new Set(all.flatMap(tagsOf))]} />`}
  </div>`;
}
