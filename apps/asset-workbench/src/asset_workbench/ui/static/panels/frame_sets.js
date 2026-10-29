"use strict";

// The frame sets place: the open game's sets, from its own folder and each footage folder it
// reads (canvas 2026-10-24, S2), with what each takes on disk, what was made from it and which
// catalog entries use it. It narrows to one source (?project=<id>), and a set can be opened in
// its build step or removed from here. Laid out as the library is: the same toolbar, cards, keys
// and a drawer for the one in focus.

import { useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { bytesText, dayText, plural } from "../lib/format.js";
import { setHashParams, useHashParam } from "../lib/route.js";
import { gridActions, useGridCursor } from "../lib/gridcursor.js";
import { defineKeys } from "../lib/keymap.js";
import { useBanner } from "../ui/banner.js";
import { KeyHints } from "../ui/key_hints.js";
import { SelectBox as Dropdown } from "../ui/select.js";
import { QueryInput } from "../ui/query_input.js";
import { IconArrowRight, IconChecklist, IconChevronLeft, IconExpand, IconFilm } from "../ui/icons.js";
import { ItemMenu } from "../shared/item_menu.js";
import { History } from "../shared/history.js";
import { FrameSetViewer } from "../shared/frameviewer.js";
import { ImageTile } from "../shared/imagetile.js";
import { RemoveSheet } from "../shared/removeset.js";
import * as api from "../lib/api.js";
import { ChipGroup } from "../ui/chip.js";
import { Thumb } from "../shared/thumb.js";
import { TILE_SIZE_ACTIONS, TileSize, tileClass, tileSizeActions, useTileSize } from "../shared/tilesize.js";
import { useAnswer } from "../lib/hooks.js";
import { RemoveSelected, SelectionBar } from "../shared/marks.js";
import { EmptyState, Loading, NoMatch } from "../ui/empty.js";
import { PageHead } from "../ui/page_head.js";
import { Drawer } from "../ui/drawer.js";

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

// The frame sets' keys (lib/keymap.js), under the grid, as in the library; a click opens the drawer.
defineKeys("framesets", gridActions({
  select: { keys: ["x"], label: "select" },
  remove: { keys: ["delete", "backspace"], label: "remove" },
  details: { keys: ["enter"], label: "details", fixed: true },
  ...TILE_SIZE_ACTIONS,
}));

const keyOf = (s) => `${s.path}\n${s.name}`;
const when = (iso) => dayText(iso);
const sizeLine = (s) => `${plural(s.count, "frame")}${s.bytes != null ? ` · ${bytesText(s.bytes)}` : ""}`;

// The right-hand drawer, headed as the library's: what the set is, then its history (which says
// what it was made from), the catalog entries using it, and the ways on.
function SetDrawer({ set, onClose, onOpen, onShow, onRemove }) {
  return html`<${Drawer} className="lib-drawer" label="about this frame set" scrim onClose=${onClose}
    lead=${html`<${Thumb} item=${{ kind: "frameset", ref: set.name, project: set.project_path }} lazy=${false} />`}
    title=${set.name} titleTip=${set.path}
    meta=${[
      html`<span class="mono">${sizeLine(set)}</span>`,
      `${set.project}${set.updated ? ` · ${when(set.updated)}` : ""}${set.external ? " · a folder opened as it is" : ""}`,
    ]}
    foot=${html`<div class="lib-drawer-actions">
      ${!set.external && html`<button class="btn text small remove" onClick=${() => onRemove([set])}>remove…</button>`}
      <button class="btn tonal small" onClick=${() => onShow(set)}>show frames</button>
      <button class="btn filled small" onClick=${() => onOpen(set)}>open in pick <${IconArrowRight} size="sm" /></button>
    </div>`}>
    ${!set.external && html`<${History} key=${keyOf(set)} kind="frameset" id=${set.name} project=${set.project_path}
      empty="Not made from another set, and nothing has been made from it yet." />`}
    <div class="cap">used by</div>
    ${set.used_by.length === 0
      ? html`<${EmptyState} inline icon=${IconChecklist} title="nothing links to this set">A catalog slot that links it shows here.<//>`
      : html`<ul class="fs-used">${set.used_by.map((u) => html`<li key=${u}>${u}</li>`)}</ul>`}
  <//>`;
}

export function FrameSetsPlace({ game, version, onChanged, onOpenSet, onBack }) {
  const showBanner = useBanner();
  // The source the list is narrowed to (its id), kept in the address; none lists every source.
  const projectId = useHashParam("project");
  const [filter, setFilter] = useState("all");
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState("newest");
  // The tile size is remembered for the whole workbench, not per game.
  const [tiles, setTiles] = useTileSize("framesets", "global");
  const [focus, setFocus] = useState(null); // keyOf the set whose drawer is open
  const [selected, setSelected] = useState(new Set());
  const [removing, setRemoving] = useState(null); // the sets the remove sheet is for
  const [viewing, setViewing] = useState(null); // keyOf the set whose frames the viewer shows

  const [data, , load] = useAnswer(() => api.framesets.overview(), [version], { onError: (e) => showBanner.error(e) });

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
  const under = (at) => (at === null ? null : shown[at]);
  const { cursor, gridRef } = useGridCursor({
    count: shown.length, active: data !== null && removing === null && viewed === null,
    onEscape: () => setSelected(new Set()), scope: "framesets",
    on: {
      ...tileSizeActions(tiles, setTiles),
      remove: (event, at) => {
        const set = under(at);
        const list = chosen.length || !set ? chosenNow.current : [set];
        if (!removable(list).length) return false;
        event.preventDefault();
        ask(list);
      },
      select: (event, at) => {
        const set = under(at);
        if (!set || set.external) return false;
        event.preventDefault();
        toggle(set);
      },
      details: (event, at) => {
        const set = under(at);
        if (!set || (event.target && /^(BUTTON|A)$/.test(event.target.tagName))) return false;
        event.preventDefault();
        setFocus(keyOf(set));
      },
    },
  });

  const done = (results) => {
    showBanner.done(`removed ${plural(results.length, "set")} and what was built from ${results.length === 1 ? "it" : "them"}`);
    setRemoving(null);
    setSelected(new Set());
    setFocus(null);
    setViewing(null);
    load();
    onChanged();
  };

  // A card's ItemMenu: show frames, open in pick, and remove… last unless the set is a folder
  // opened as it is.
  const menuOf = (s) => html`<${ItemMenu} label=${`${s.name}: show frames, open in pick or remove`}
    title="show frames, open in pick, or remove" onRemove=${s.external ? null : () => ask([s])}
    items=${[
      { id: "show", label: "show frames", icon: html`<${IconExpand} size="md" />`, onPick: () => show(s) },
      { id: "open", label: "open in pick", icon: html`<${IconArrowRight} size="md" />`, onPick: () => open(s) },
    ]} />`;
  const badgeOf = (s) => (s.from
    ? html`<span class="kind-badge fs-badge" title=${`made from ${s.from}`}>↩ ${s.from}</span>`
    : s.external ? html`<span class="kind-badge fs-badge" title=${s.path}>folder</span>` : null);
  // Floats over the grid, docked above the key hints, so selecting never moves a tile.
  const bulkBar = chosen.length > 0 && html`<${SelectionBar} count=${chosen.length} label="selected frame sets" onClear=${() => setSelected(new Set())}>
      <span class="grow"></span>
      <${RemoveSelected} count=${chosen.length} onClick=${() => ask(chosen)} />
    <//>`;

  return html`<div class="stage library">
    <${PageHead} title="frame sets" hint=${`the sets of ${game || "this game"}, from every source`}
      count=${data !== null && `${plural(all.length, "set")}${bytes > 0 ? ` · ${bytesText(bytes)}` : ""}${!narrowed && projects.length > 1
        ? ` · ${plural(projects.length, "source")}` : ""}`}>
      ${data && data.active && data.active.set && html`<button type="button" class="btn text small" onClick=${onBack}><${IconChevronLeft} size="md" /> back to ${data.active.set}</button>`}
    <//>
    <div class="lib-split">
    <div class="stage-body">
      ${data === null
        ? html`<${Loading}>reading the frame sets…<//>`
        : all.length === 0 && !narrowed
        ? html`<${EmptyState} icon=${IconFilm} title="no frame sets yet">Build one from kept renders in the
            gallery, import a folder or a video, or add footage to the game from its tab.<//>`
        : html`
          <${ChipGroup} className="lib-kinds" label="which sets" value=${filter} onChange=${setFilter}
            options=${FILTERS.map((f) => ({ value: f.id, label: f.label, count: countOf(f) }))} />
          <div class="lib-tools">
            <div class="lib-search">
              <${QueryInput} label="search frame sets" value=${query} onChange=${setQuery} keys=${[]} suggestions=${[]}
                placeholder="search a name, source or the set it was made from" />
            </div>
            ${projects.length > 1 && html`<div class="lib-pick"><span>source</span>
              <${Dropdown} label="source" value=${narrowed ? narrowed.id : "all"}
                onChange=${(e) => setHashParams({ project: e.currentTarget.value === "all" ? null : e.currentTarget.value })}
                options=${[
                  { value: "all", label: "all sources", detail: `everything in ${game || "this game"}` },
                  ...projects.map((p, i) => ({ value: p.id, label: p.label, detail: i === 0 ? "the main folder" : "footage folder" })),
                ]} /></div>`}
            <div class="lib-pick"><span>sort</span>
              <${Dropdown} label="sort" value=${sort} onChange=${(e) => setSort(e.currentTarget.value)}
                options=${SORTS.map((s) => [s.id, s.label])} /></div>
            <div class="lib-pick"><span>size</span><${TileSize} value=${tiles} onChange=${setTiles} /></div>
          </div>
          ${shown.length === 0
            ? html`${bulkBar}${all.length === 0
                ? html`<${EmptyState} icon=${IconFilm} title="no frame sets from this source">Pick all sources.<//>`
                : html`<${NoMatch} title=${query.trim() ? `no set matches “${query.trim()}”` : "no set matches"}
                    clear=${`clear filters, show all ${all.length}`} onClear=${() => { setQuery(""); setFilter("all"); }}>The
                    search and the filter above hide every set.<//>`}`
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
              <${KeyHints} scope="framesets" dock=${bulkBar} />`}`}
    </div>
    ${focused && html`<${SetDrawer} set=${focused} onClose=${() => setFocus(null)} onOpen=${open} onShow=${show} onRemove=${ask} />`}
    </div>
    ${viewed && html`<${FrameSetViewer} key=${viewing} set=${viewed} onClose=${() => setViewing(null)} onOpen=${open} onStep=${step}
      onRemove=${viewed.external ? undefined : (s) => { setViewing(null); ask([s]); }} />`}
    ${removing && html`<${RemoveSheet} sets=${removing} onClose=${() => setRemoving(null)} onDone=${done} />`}
  </div>`;
}
