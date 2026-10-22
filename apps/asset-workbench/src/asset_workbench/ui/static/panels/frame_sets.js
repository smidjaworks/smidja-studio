"use strict";

// The frame sets place: the sets of every project the workbench knows, open or not, with what
// each takes on disk, what was made from it and which catalog entries use it. It narrows to one
// project (?project=<id>, which the set bar's "manage sets…" sets), and a set can be opened in
// its build step or removed from here, in any project. Laid out as the library is: the same
// toolbar, cards, keys and a drawer for the one in focus.

import { useRef, useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { bytesText, plural } from "../lib/format.js";
import { setHashParams, useHashParam } from "../lib/route.js";
import { useGridCursor } from "../lib/gridcursor.js";
import { useBanner } from "../ui/banner.js";
import { KeyHints, MenuButton, QueryInput, SelectBox as Dropdown } from "../ui/components.js";
import { IconArrowRight, IconExpand, IconMore, IconTrash, IconX } from "../ui/icons.js";
import { History } from "../shared/history.js";
import { FrameSetViewer } from "../shared/frameviewer.js";
import { ImageTile } from "../shared/imagetile.js";
import { RemoveSheet } from "../shared/removeset.js";
import * as api from "../lib/api.js";
import { ChipGroup } from "../ui/chip.js";
import { Thumb } from "../shared/thumb.js";
import { TILE_SIZE_KEYS, TileSize, tileClass, tileSizeKey, useTileSize } from "../shared/tilesize.js";

const FILTERS = [
  { id: "all", label: "all" },
  { id: "derived", label: "made from another", test: (s) => !!s.from },
  { id: "unused", label: "unused", test: (s) => s.used_by.length === 0 && !s.parent_of },
];

const SORTS = [
  { id: "newest", label: "newest first", by: (a, b) => (b.updated || "").localeCompare(a.updated || "") },
  { id: "largest", label: "largest first", by: (a, b) => (b.bytes || 0) - (a.bytes || 0) },
  { id: "name", label: "name", by: (a, b) => a.name.localeCompare(b.name) || a.project.localeCompare(b.project) },
];

// What the keys do, under the grid, as in the library; a click opens the drawer.
const KEYS = [
  ["← ↑ ↓ →", "move"],
  ["x", "select"],
  ["del", "remove"],
  ["enter", "details"],
  ["esc", "clear selection"],
  TILE_SIZE_KEYS,
];

const keyOf = (s) => `${s.path}\n${s.name}`;
const when = (iso) => (iso ? new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" }) : "");
const sizeLine = (s) => `${plural(s.count, "frame")}${s.bytes != null ? ` · ${bytesText(s.bytes)}` : ""}`;

// The right-hand drawer, headed as the library's: what the set is, then its history (which says
// what it was made from), the catalog entries using it, and the ways on.
function SetDrawer({ set, onClose, onOpen, onShow, onRemove }) {
  return html`<aside class="lib-drawer" aria-label="about this frame set">
    <div class="lib-drawer-head">
      <${Thumb} item=${{ kind: "frameset", ref: set.name, project: set.project_path }} lazy=${false} />
      <div class="lib-drawer-title">
        <b title=${set.path}>${set.name}</b>
        <span class="mono hint">${sizeLine(set)}</span>
        <span class="hint">${set.project}${set.updated ? ` · ${when(set.updated)}` : ""}${set.external ? " · a folder opened as it is" : ""}</span>
      </div>
      <button class="icon-btn" aria-label="close" title="close" onClick=${onClose}><${IconX} size=${14} /></button>
    </div>
    ${!set.external && html`<${History} key=${keyOf(set)} kind="frameset" id=${set.name} project=${set.project_path}
      empty="Not made from another set, and nothing has been made from it yet." />`}
    <div class="cap">used by</div>
    ${set.used_by.length === 0
      ? html`<div class="hint">No catalog entry links to this set.</div>`
      : html`<ul class="fs-used">${set.used_by.map((u) => html`<li key=${u}>${u}</li>`)}</ul>`}
    <div class="cap">go to</div>
    <div class="lib-drawer-actions">
      <button class="btn filled small" onClick=${() => onOpen(set)}>open in pick <${IconArrowRight} size=${12} /></button>
      <button class="btn tonal small" onClick=${() => onShow(set)}>show frames</button>
      ${!set.external && html`<button class="btn tonal small" onClick=${() => onRemove([set])}>remove…</button>`}
    </div>
  </aside>`;
}

export function FrameSetsPlace({ version, onChanged, onOpenSet, onBack }) {
  const showBanner = useBanner();
  const [data, setData] = useState(null);
  // The project the list is narrowed to (its id), kept in the address; none lists every project.
  const projectId = useHashParam("project");
  const [filter, setFilter] = useState("all");
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState("newest");
  // The place belongs to no project, so its tile size is remembered for the whole workbench.
  const [tiles, setTiles] = useTileSize("framesets", "global");
  const [focus, setFocus] = useState(null); // keyOf the set whose drawer is open
  const [selected, setSelected] = useState(new Set());
  const [removing, setRemoving] = useState(null); // the sets the remove sheet is for
  const [viewing, setViewing] = useState(null); // keyOf the set whose frames the viewer shows

  const load = () => api.framesets.overview().then(setData).catch((e) => showBanner(e, true));
  useEffect(() => { load(); }, [version]);

  const projects = data ? data.projects : [];
  const narrowed = projects.find((p) => p.id === projectId) || null;
  const all = projects
    .filter((p) => !narrowed || p === narrowed)
    .flatMap((p) => p.sets.map((s) => ({ ...s, project: p.label, project_path: p.path, parent_of: p.sets.some((o) => o.from === s.name) })))
    .sort(SORTS.find((s) => s.id === sort).by);
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  const matched = all.filter((s) => words.every((w) => `${s.name} ${s.project} ${s.from || ""}`.toLowerCase().includes(w)));
  const shown = matched.filter((s) => (FILTERS.find((f) => f.id === filter).test || (() => true))(s));
  const countOf = (f) => (f.test ? matched.filter(f.test).length : matched.length);
  const bytes = all.reduce((sum, s) => sum + (s.bytes || 0), 0);
  const focused = all.find((s) => keyOf(s) === focus) || null;
  const viewed = shown.find((s) => keyOf(s) === viewing) || null;
  const chosen = all.filter((s) => selected.has(keyOf(s)));
  const toggle = (s) => setSelected((prev) => {
    const next = new Set(prev);
    next.has(keyOf(s)) ? next.delete(keyOf(s)) : next.add(keyOf(s));
    return next;
  });
  const removable = (list) => list.filter((s) => !s.external).map((s) => ({ name: s.name, project: s.project_path }));
  const ask = (list) => { if (removable(list).length) setRemoving(removable(list)); };
  const open = (s) => onOpenSet({ project_path: s.project_path, set: s.name });
  const show = (s) => setViewing(keyOf(s));
  // The viewer's [ and ] go to the set before or after it, in the order the grid shows.
  const step = (delta) => {
    const at = shown.findIndex((s) => keyOf(s) === viewing);
    const next = shown[at + delta];
    if (next) setViewing(keyOf(next));
  };

  // The keyboard cursor (lib/gridcursor.js), as in the library. Delete takes the selection when
  // there is one, else the tile under the cursor, else the set whose drawer is open. Read from a
  // ref set each render, since the listener is put back only after the next paint.
  const chosenNow = useRef([]);
  chosenNow.current = chosen.length ? chosen : focused ? [focused] : [];
  const { cursor, gridRef } = useGridCursor({
    count: shown.length, active: data !== null && removing === null && viewed === null,
    onEscape: () => setSelected(new Set()),
    onKey: (event, at) => {
      if (tileSizeKey(event, tiles, setTiles)) return;
      const set = at === null ? null : shown[at];
      if (event.key === "Delete" || event.key === "Backspace") {
        const list = chosen.length || !set ? chosenNow.current : [set];
        if (removable(list).length) { event.preventDefault(); ask(list); }
        return;
      }
      if (!set) return;
      const onButton = event.target && /^(BUTTON|A)$/.test(event.target.tagName);
      if (event.key.toLowerCase() === "x" && !set.external) { event.preventDefault(); toggle(set); }
      else if (event.key === "Enter" && !onButton) { event.preventDefault(); setFocus(keyOf(set)); }
    },
  });

  const done = (results) => {
    showBanner(`removed ${plural(results.length, "set")} and what was built from ${results.length === 1 ? "it" : "them"}`);
    setRemoving(null);
    setSelected(new Set());
    setFocus(null);
    setViewing(null);
    load();
    onChanged();
  };

  // A card's menu, where the library's open-in menu sits: show frames, open in pick, and remove at its foot
  // unless the set is a folder opened as it is. A click on it is not a click on the card.
  const menuOf = (s) => html`<span class="open-in" onClick=${(e) => e.stopPropagation()}>
    <${MenuButton} icon=${html`<${IconMore} size=${14} />`} label=${`${s.name}: show frames, open in pick or remove`}
      title="show frames, open in pick, or remove" onPick=${(id) => (id === "show" ? show(s) : id === "open" ? open(s) : ask([s]))}
      items=${[
        { id: "show", label: "show frames", icon: html`<${IconExpand} size=${14} />` },
        { id: "open", label: "open in pick", icon: html`<${IconArrowRight} size=${14} />` },
        ...(s.external ? [] : ["divider", { id: "remove", label: "remove…", icon: html`<${IconTrash} size=${14} />`, danger: true }]),
      ]} />
  </span>`;
  const badgeOf = (s) => (s.from
    ? html`<span class="kind-badge fs-badge" title=${`made from ${s.from}`}>↩ ${s.from}</span>`
    : s.external ? html`<span class="kind-badge fs-badge" title=${s.path}>folder</span>` : null);
  // Floats over the grid, docked above the key hints, so selecting never moves a tile.
  const bulkBar = chosen.length > 0 && html`<div class="bulk" role="group" aria-label="selected frame sets">
    <div class="bulk-row">
      <span class="bulk-count">${chosen.length} selected
        <button type="button" class="icon-btn" aria-label="clear selection" title="clear selection (esc)"
          onClick=${() => setSelected(new Set())}><${IconX} size=${12} /></button></span>
      <span class="grow"></span>
      <button type="button" class="btn danger small" onClick=${() => ask(chosen)}>remove ${chosen.length}…</button>
    </div>
  </div>`;

  return html`<div class="stage library">
    <div class="stage-head">
      <span class="stage-title">frame sets</span>
      ${data !== null && html`<span class="count">${plural(all.length, "set")}${bytes > 0 && ` · ${bytesText(bytes)}`}${!narrowed && projects.length > 1 &&
        ` · ${plural(projects.length, "project")}`}</span>`}
      <span class="grow"></span>
      ${narrowed && data.active && narrowed.id === data.active.id && html`<button type="button" class="btn text small" onClick=${onBack}>← back to ${narrowed.label}</button>`}
      <span class="hint">the sets of every project, open or not</span>
    </div>
    <div class="lib-split">
    <div class="stage-body">
      ${data === null
        ? html`<div class="muted">loading…</div>`
        : all.length === 0 && !narrowed
        ? html`<div class="no-match">
            <div class="no-match-title">no frame sets yet</div>
            <div class="hint">Build one from kept renders in a project's gallery, or import a folder or a video.</div>
          </div>`
        : html`
          <${ChipGroup} className="lib-kinds" label="which sets" value=${filter} onChange=${setFilter}
            options=${FILTERS.map((f) => ({ value: f.id, label: f.label, count: countOf(f) }))} />
          <div class="lib-tools">
            <div class="lib-search">
              <${QueryInput} label="search frame sets" value=${query} onChange=${setQuery} keys=${[]} suggestions=${[]}
                placeholder="search a name, project or the set it was made from" />
            </div>
            <div class="lib-pick"><span>project</span>
              <${Dropdown} label="project" value=${narrowed ? narrowed.id : "all"}
                onChange=${(e) => setHashParams({ project: e.currentTarget.value === "all" ? null : e.currentTarget.value })}
                options=${[["all", "all projects"], ...projects.map((p) => [p.id, p.label])]} /></div>
            <div class="lib-pick"><span>sort</span>
              <${Dropdown} label="sort" value=${sort} onChange=${(e) => setSort(e.currentTarget.value)}
                options=${SORTS.map((s) => [s.id, s.label])} /></div>
            <div class="lib-pick"><span>size</span><${TileSize} value=${tiles} onChange=${setTiles} /></div>
          </div>
          ${shown.length === 0
            ? html`${bulkBar}<div class="no-match">
                <div class="no-match-title">${all.length === 0 ? "no frame sets in this project" : "no set matches"}</div>
                <div class="hint">${all.length === 0 ? "Pick all projects, or build one in this project's gallery." : "Clear the search or pick another filter."}</div>
              </div>`
            : html`<div class=${"gallery-grid " + tileClass(tiles)} ref=${gridRef}>
                ${shown.map((s, at) => html`<${ImageTile} key=${keyOf(s)} item=${{ prompt: s.name }} at=${at} cursor=${at === cursor}
                  src=${api.catalog.framesetThumbUrl(s.project_path, s.name, 320)} badge=${badgeOf(s)}
                  className=${"static" + (focus === keyOf(s) ? " focus" : "")}
                  selected=${selected.has(keyOf(s))}
                  onClick=${() => setFocus(focus === keyOf(s) ? null : keyOf(s))}
                  onOpen=${() => show(s)} dblOpen=${false} openLabel="show every frame" openTitle="show frames"
                  onSelect=${s.external ? undefined : () => toggle(s)}
                  caption=${html`<span class="fs-cap" title=${`${s.name}
${s.project}${s.from ? ` · made from ${s.from}` : ""}`}>
                    <span class="name">${s.name}</span><span class="mono lib-date">${sizeLine(s)}</span></span>`}
                  tools=${menuOf(s)} />`)}
              </div>
              <${KeyHints} keys=${KEYS} dock=${bulkBar} />`}`}
    </div>
    ${focused && html`<${SetDrawer} set=${focused} onClose=${() => setFocus(null)} onOpen=${open} onShow=${show} onRemove=${ask} />`}
    </div>
    ${viewed && html`<${FrameSetViewer} key=${viewing} set=${viewed} onClose=${() => setViewing(null)} onOpen=${open} onStep=${step}
      onRemove=${viewed.external ? undefined : (s) => { setViewing(null); ask([s]); }} />`}
    ${removing && html`<${RemoveSheet} sets=${removing} onClose=${() => setRemoving(null)} onDone=${done} />`}
  </div>`;
}
