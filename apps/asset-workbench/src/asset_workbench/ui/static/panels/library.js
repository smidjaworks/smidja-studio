"use strict";

// The library view: every image saved in the open game, in one place. It sits
// outside the project's steps. Search and sort narrow the list first; the star and tag filter, the bulk
// bar and the viewer then work on what is left, as they do in the gallery.
// The server does the searching, sorting and counting (catalog/library_query.py): every
// pick here is a term added to the search text, and the list comes a page at a time.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useAnswer, useNearEnd } from "../lib/hooks.js";
import { dropHashParam, hashParams, setHashParams, useHashParam } from "../lib/route.js";
import { useBanner } from "../ui/banner.js";
import { IconArrowRight, IconLibrary } from "../ui/icons.js";
import { Lightbox } from "../shared/lightbox.js";
import { OpenIn } from "../shared/open_in.js";
import { ItemMenu } from "../shared/item_menu.js";
import { History } from "../shared/history.js";
import { ImageTile } from "../shared/imagetile.js";
import { KeyHints, QueryInput, SelectBox as Dropdown } from "../ui/components.js";
import { gridActions, useGridCursor } from "../lib/gridcursor.js";
import { defineKeys } from "../lib/keymap.js";
import { Marks, MarksBulk, NO_FILTER, NoMatch, useMarked } from "../shared/marks.js";
import { saveBlob } from "../lib/download.js";
import { ExportDialog } from "../shared/exportdialog.js";
import { RemoveDialog } from "../shared/remove_dialog.js";
import { AssignDialog } from "../shared/assign_dialog.js";
import * as api from "../lib/api.js";
import { Chip, ChipGroup } from "../ui/chip.js";
import { Thumb, libraryRef } from "../shared/thumb.js";
import { TILE_SIZE_ACTIONS, TileSize, tileClass, tileSizeActions, useTileSize } from "../shared/tilesize.js";
import { dayText, plural, sizeText } from "../lib/format.js";
import { SavedQueries, suggestionsOf, term } from "../shared/saved_queries.js";
import { EmptyState, Loading } from "../ui/empty.js";
import { PageHead } from "../ui/page_head.js";
import { Drawer } from "../ui/drawer.js";
import { CopyFromGame } from "../shared/copy_from_game.js";
import { RotateDialog } from "../shared/rotate_dialog.js";
import { MakeCharacter } from "../shared/character_dialog.js";
import { t, tn } from "../lib/i18n.js";

const PAGE = 120;
const SEARCH_DELAY = 150; // ms of quiet after typing before the server is asked
const QUERY_KEYS = ["tag", "label", "kind", "starred", "missing"];

const SORTS = [
  { id: "newest", label: "newest first" },
  { id: "oldest", label: "oldest first" },
  { id: "starred", label: "starred first" },
];

// The library's keys (lib/keymap.js), under the grid; a click opens the lineage drawer rather than selecting.
defineKeys("library", gridActions({
  star: { keys: ["s"], label: "star" },
  select: { keys: ["x"], label: "select" },
  remove: { keys: ["delete", "backspace"], label: "remove" },
  details: { keys: ["enter"], label: "details", fixed: true },
  ...TILE_SIZE_ACTIONS,
}));

// What a tile's caption says of an entry: its size when known, else its seed, else its frames
// or kind. The project, the same on most tiles, is in the caption's tooltip and the drawer.
function tileWhat(entry) {
  if (entry.width) return sizeText(entry.width, entry.height);
  if (entry.seed != null) return `seed ${entry.seed}`;
  if (entry.count) return `${entry.count} frames`;
  return kindOf(entry);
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
// What rotate and make character take: a still whose file is there.
const isPicture = (entry) => kindOf(entry) === "still" && entry.exists !== false;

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
  return html`<${Drawer} className="lib-drawer" label="where this came from" scrim onClose=${onClose}
    lead=${html`<${Thumb} item=${libraryRef(entry.id, entry.kind)} lazy=${false} />`}
    title=${entry.label || kindOf(entry) || "image"} titleTip=${entry.file}
    meta=${[
      html`<span class="mono">${kindOf(entry)}${entry.count ? ` · ${entry.count} frames` : ""}${
        entry.width ? ` · ${sizeText(entry.width, entry.height)}` : ""}</span>`,
      `${entry.project || ""} · ${dayText(entry.created)}`,
    ]}
    foot=${canOpen && html`<div class="lib-drawer-actions">
        <button class="btn filled small" onClick=${() => onOpenSet(lineage)}>
          open the frame set <${IconArrowRight} size="sm" /></button>
        <button class="btn tonal small" onClick=${() => onOpenRenders(lineage)}>
          the renders <${IconArrowRight} size="sm" /></button>
      </div>`}>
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
  <//>`;
}


// The entries fitting `q` in `sort` order, a page at a time. A new search asks for the first
// page after a pause in typing; `reload` asks again for as many as are loaded; `more` adds a page.
function useLibraryPages(q, sort, showBanner) {
  const key = `${sort}\n${q}`;
  const [page, setPage] = useState({ key: null, entries: null, total: 0 });
  const [tick, setTick] = useState(0);
  const asking = useRef(false);
  useEffect(() => {
    let current = true;
    const same = page.key === key;
    const run = () =>
      api.library.search(q, { sort, limit: same ? Math.max(PAGE, (page.entries || []).length) : PAGE })
        .then((d) => current && setPage({ key, entries: d.entries, total: d.total }))
        .catch((e) => { if (current) { setPage({ key, entries: [], total: 0 }); showBanner.error(e); } });
    const timer = setTimeout(run, same || page.key === null ? 0 : SEARCH_DELAY);
    return () => { current = false; clearTimeout(timer); };
  }, [key, tick]);
  const more = () => {
    if (asking.current || page.key !== key || !page.entries || page.entries.length >= page.total) return;
    asking.current = true;
    api.library.search(q, { sort, limit: PAGE, offset: page.entries.length })
      .then((d) => setPage((now) => {
        if (now.key !== key) return now;
        const held = new Set(now.entries.map((e) => e.id));
        return { ...now, entries: [...now.entries, ...d.entries.filter((e) => !held.has(e.id))], total: d.total };
      }))
      .catch((e) => showBanner.error(e))
      .finally(() => { asking.current = false; });
  };
  const setEntries = (change) =>
    setPage((now) => ({ ...now, entries: typeof change === "function" ? change(now.entries || []) : change }));
  return {
    entries: page.key === null ? null : page.entries,
    total: page.total,
    hasMore: !!page.entries && page.entries.length < page.total,
    more,
    setEntries,
    reload: () => setTick((n) => n + 1),
  };
}

// Calls `more` as the element `ref` holds scrolls near.
const NO_FACETS = { total: 0, kinds: {}, projects: [], tags: [], missing: 0, matched: { count: 0, starred: 0, tags: [] } };

// `onCharacter(made)` hears a character made from library pictures; `onBuilt(result)` a frame set
// rotate made of a picture's sides.
export function LibraryView({ game, onOpenSet, onOpenRenders, onCharacter = null, onBuilt = null }) {
  const showBanner = useBanner();
  const fail = (e) => showBanner.error(e);
  // The filters and the open image are kept in the address (?kind=&q=&sort=&missing=1&item=<id>),
  // so a reload or a pasted link brings the same view back.
  const asked = hashParams();
  const [kind, setKind] = useState(asked.kind || "all");
  const [focus, setFocus] = useState(null); // the entry whose lineage the drawer shows
  const [query, setQuery] = useState(asked.q || "");
  const [copying, setCopying] = useState(false);
  const [sort, setSort] = useState(asked.sort || "newest");
  // The tile size is remembered for the whole workbench, not per game.
  const [tiles, setTiles] = useTileSize("library", "global");
  const [missingOnly, setMissingOnly] = useState(asked.missing === "1");
  useEffect(() => {
    setHashParams({
      kind: kind === "all" ? null : kind, q: query,
      sort: sort === "newest" ? null : sort, missing: missingOnly ? "1" : null,
    });
  }, [kind, query, sort, missingOnly]);
  // The star and tag bar's picks, held here because they go to the server with the search.
  const filterState = useState(NO_FILTER);
  const [filter] = filterState;

  // Every pick is a term of one search: the narrowing ones (the star and tag bar counts
  // within them), then the bar's own.
  const needle = query.trim();
  const narrowing = [
    needle, kind !== "all" && `kind:${kind}`, missingOnly && "missing:yes",
  ].filter(Boolean).join(" ");
  const searched = [
    narrowing, filter.starredOnly && "starred:yes", ...filter.tags.map((t) => term("tag", t)),
  ].filter(Boolean).join(" ");

  const pages = useLibraryPages(searched, sort, showBanner);
  // Up when the library changed, so the counts and the collections are asked for again.
  const [revision, setRevision] = useState(0);
  const changed = () => setRevision((n) => n + 1);
  const [facets] = useAnswer(() => api.library.facets(narrowing), [narrowing, revision],
    { delay: SEARCH_DELAY, onError: fail });
  const [kept] = useAnswer(() => api.library.collections(), [revision], { onError: fail });
  const collections = kept ? kept.collections : [];

  const [open, setOpenState] = useState(null); // index into what is shown
  const itemParam = useHashParam("item");
  const setOpen = (index) => {
    if (index === null && dropHashParam("item")) return; // the address changes, and the viewer follows it
    setOpenState(index);
    if (index === null) return;
    // Near the end of what is loaded the next page comes, so the viewer can go on.
    if (index >= shown.length - 2) pages.more();
    const id = shown[Math.min(index, shown.length - 1)]?.id;
    setHashParams({ item: id ?? null }, { push: open === null && id != null });
  };
  const [exporting, setExporting] = useState(null); // the entries the export dialog is open for
  const [removing, setRemoving] = useState(null); // the entries the "remove?" question is open for
  const [assigning, setAssigning] = useState(null); // the sheet or animation "assign to catalog" is open for
  const [rotating, setRotating] = useState(null); // the picture rotate is open for
  const [characterFor, setCharacterFor] = useState(null); // the pictures make character is open for

  const all = pages.entries || [];
  const counts = facets || NO_FACETS;
  const missing = counts.missing;
  // What the star and tag bar counts: what the narrowing picks leave.
  const totals = { all: counts.matched.count, starred: counts.matched.starred, tags: counts.matched.tags };

  // A star or a tag changes the counts; the list itself is changed in place.
  const mark = (ids, change) => api.library.mark(ids, change).then((r) => { changed(); return r; });
  const marked = useMarked(all, pages.setEntries, mark, showBanner, filterState);
  const narrowingAny = kind !== "all" || missingOnly || needle !== "";
  const clearAll = () => {
    setQuery(""); setKind("all"); setMissingOnly(false); marked.setFilter(NO_FILTER);
  };
  const saveCollection = (name) =>
    api.library.saveCollection(name, needle)
      .then((r) => {
        showBanner(r.replaced ? `replaced the collection “${r.collection.name}”` : `saved the collection “${r.collection.name}”`);
        changed();
        return true;
      })
      .catch(fail);
  const dropCollection = (c) => api.library.removeCollection(c.id).then(changed).catch(fail);
  const suggestions = suggestionsOf({ tags: counts.tags });
  const kindCount = (id) => (id === "all" ? counts.total : counts.kinds[id] || 0);
  const focused = focus && all.find((e) => e.id === focus);

  // Out of the library's list only: the files are left where they are.
  const remove = (chosen) => {
    const ids = chosen.map((entry) => entry.id);
    const again = () => { pages.reload(); changed(); };
    return Promise.all(ids.map((id) => api.library.remove(id)))
      .then(() => {
        marked.deselect(ids);
        if (ids.includes(focus)) setFocus(null);
        pages.setEntries((now) => now.filter((e) => !ids.includes(e.id)));
        showBanner.done(`removed ${plural(chosen.length, "item")} from the library`);
        again();
        return true;
      })
      .catch((e) => { fail(e); again(); return false; });
  };

  const noun = (n) => `${plural(n, "image")}`;
  const exportZip = (chosen) =>
    api.library
      .exportZip(chosen.map((entry) => entry.id))
      .then((blob) => {
        saveBlob(blob, "library.zip");
        showBanner.done(`exported ${noun(chosen.length)} as library.zip`);
        return true;
      })
      .catch((e) => { fail(e); return false; });
  const exportFolder = (chosen, folder) =>
    api.library
      .exportFolder(chosen.map((entry) => entry.id), folder)
      .then((r) => {
        showBanner.done(`copied ${noun(r.written)} to ${r.folder}` + (r.renamed ? ` · ${r.renamed} renumbered, the old ones kept` : ""));
        return true;
      })
      .catch((e) => { fail(e); return false; });

  // A character is drawn from pictures: a clip, track, sheet or animation chosen with them is left out, said in the banner.
  const toCharacter = (chosen) => {
    const pictures = chosen.filter(isPicture);
    const left = chosen.length - pictures.length;
    const why = t("a character is made from pictures");
    if (left) showBanner(pictures.length ? tn(left, "{n} left out: {why}", "{n} left out: {why}", { why }) : why);
    if (pictures.length) setCharacterFor(pictures);
  };
  // The workbench's own actions on a picture, in its ItemMenu and the viewer: rotate one, make a character of them.
  const alsoFor = (chosen) => [
    ...(chosen.length === 1 && isPicture(chosen[0]) ? [{ id: "rotate", label: t("rotate…"), onPick: () => setRotating(chosen[0]) }] : []),
    ...(chosen.every(isPicture) && onCharacter ? [{ id: "character", label: t("make character…"), onPick: () => toCharacter(chosen) }] : []),
  ];

  const shown = marked.shown;
  // The next page comes as the end is scrolled near; the cursor asks for it at the last tile.
  const sentinelRef = useRef(null);
  useNearEnd(sentinelRef, pages.more, pages.hasMore);
  const batches = { limit: shown.length, held: pages.hasMore ? pages.total - all.length : 0, more: pages.more, sentinelRef };
  const orderKey = shown.map((e) => e.id).join(",");
  const openId = open === null ? null : shown[Math.min(open, shown.length - 1)]?.id ?? null;
  useEffect(() => {
    if (itemParam === openId) return;
    if (itemParam === null) { setOpenState(null); return; }
    const index = shown.findIndex((e) => e.id === itemParam);
    if (index >= 0) setOpenState(index);
    else if (pages.hasMore) pages.more(); // a link to an image further down: load on until it is in
  }, [itemParam, orderKey]); // the order too: a re-sort keeps the length but moves the image
  const lightboxItems = open === null ? [] : shown.map((e) => ({ ...e, src: api.library.imageUrl(e.id) }));

  // The keyboard cursor (lib/gridcursor.js). Delete takes the selection when there is one, else
  // the tile under the cursor, else the tile whose drawer is open. Read from a ref set each
  // render, since the listener is put back only after the next paint.
  const chosenNow = useRef([]);
  chosenNow.current = marked.bulk.items.length ? marked.bulk.items : all.filter((e) => e.id === focus);
  const under = (at) => (at === null ? null : shown[at]);
  const { cursor, gridRef } = useGridCursor({
    count: shown.length, active: open === null && exporting === null && removing === null, batches,
    onEscape: marked.bulk.onClear, scope: "library",
    on: {
      ...tileSizeActions(tiles, setTiles),
      remove: (event, at) => {
        const entry = under(at);
        const chosen = marked.bulk.items.length ? marked.bulk.items : entry ? [entry] : chosenNow.current;
        if (!chosen.length) return false;
        event.preventDefault();
        setRemoving(chosen);
      },
      star: (event, at) => { const entry = under(at); if (!entry) return false; marked.apply([entry.id], { starred: !entry.starred }); },
      select: (event, at) => { const entry = under(at); if (!entry) return false; marked.toggleSelected(entry.id); },
      // A focused button already handles Enter itself.
      details: (event, at) => {
        if (!under(at) || (event.target && /^(BUTTON|A)$/.test(event.target.tagName))) return false;
        setOpen(at);
      },
    },
  });
  // The selection bar floats over the grid, docked above the key hints, so selecting never moves a tile.
  const bulkBar = html`<${MarksBulk} marked=${marked} onExport=${setExporting}
    onCharacter=${onCharacter ? toCharacter : undefined}
    onRotate=${(entry) => (isPicture(entry) ? setRotating(entry) : showBanner(t("rotate takes a picture")))}
    onDelete=${setRemoving} />`;

  return html`<div class="stage library">
    <${PageHead} title="library" hint=${`stills, sheets and animations saved in ${game || "this game"}`}
      count=${plural(counts.total, "image")}>
      <button type="button" class="btn tonal small" onClick=${() => setCopying(true)}>copy from another game…</button>
    <//>
    ${copying && html`<${CopyFromGame} kind="library" onCopied=${() => { changed(); pages.reload(); }}
      onClose=${() => setCopying(false)} />`}
    <div class="lib-split">
    <div class="stage-body">
      ${pages.entries === null || facets === null
        ? html`<${Loading}>reading the library…<//>`
        : counts.total === 0
        ? html`<${EmptyState} icon=${IconLibrary} title="nothing saved yet">Keep images in the gallery and press
            save kept; they land here, in this game's library.<//>`
        : html`
          <${ChipGroup} className="lib-kinds" label="kind" value=${kind} onChange=${setKind}
            options=${KINDS.filter((k) => !k.ifAny || kindCount(k.id) > 0 || kind === k.id)
              .map((k) => ({ value: k.id, label: k.label, count: kindCount(k.id) }))} />
          <div class="lib-tools">
            <div class="lib-search">
              <${QueryInput} label="search prompts and tags" value=${query} onChange=${setQuery}
                keys=${QUERY_KEYS} suggestions=${suggestions}
                placeholder="search, or tag:fox starred:yes kind:sheet" />
            </div>
            <div class="lib-pick"><span>sort</span>
              <${Dropdown} label="sort" value=${sort} onChange=${(e) => setSort(e.currentTarget.value)}
                options=${SORTS.map((s) => [s.id, s.label])} /></div>
            <div class="lib-pick"><span>size</span><${TileSize} value=${tiles} onChange=${setTiles} /></div>
            ${missing > 0 && html`<${Chip} on=${missingOnly} count=${missing} onClick=${() => setMissingOnly(!missingOnly)}>file missing<//>`}
          </div>
          <${SavedQueries} label="collections" className="lib-collections" kept=${collections} query=${needle}
            onPick=${(c) => setQuery(c.query === needle ? "" : c.query)} onRemove=${dropCollection} onSave=${saveCollection}
            noun="collection" name="collection" saveLabel="+ save as collection" />
          <${Marks} marked=${marked} items=${all} totals=${totals} shown=${pages.total} onExport=${setExporting}
            onDelete=${setRemoving} bulk=${false} />
          ${shown.length === 0
            ? counts.total > 0 && pages.entries !== null && html`${bulkBar}<${NoMatch} filter=${marked.filter} total=${counts.total}
                narrowing=${narrowingAny} onClear=${clearAll} />`
            : html`<div class=${"gallery-grid " + tileClass(tiles)} ref=${gridRef}>
                ${shown.map((entry, at) => html`<${ImageTile} key=${entry.id} item=${entry} at=${at} cursor=${at === cursor}
                  src=${api.library.thumbUrl(entry.id, 320)} playSrc=${api.library.imageUrl(entry.id)}
                  className=${"static" + (entry.exists === false ? " missing" : "") + (focus === entry.id ? " focus" : "")}
                  selected=${marked.selected.has(entry.id)}
                  onClick=${() => setFocus(focus === entry.id ? null : entry.id)}
                  badge=${kindOf(entry) !== "still" && html`<span class=${"kind-badge kind-" + kindOf(entry)}>${kindOf(entry)}</span>`}
                  overlay=${entry.exists === false && html`<span class="missing-tag">file missing</span>`}
                  caption=${html`<span class="name mono" title=${entry.project || ""}>${tileWhat(entry)}</span>
                    <span class="mono lib-date">${dayText(entry.created)}</span>`}
                  onSelect=${() => marked.toggleSelected(entry.id)}
                  onStar=${() => marked.apply([entry.id], { starred: !entry.starred })}
                  onOpen=${() => setOpen(shown.indexOf(entry))} dblOpen=${false}
                  tools=${html`${entry.exists !== false && html`<${OpenIn} target=${{ kind: "library", id: entry.id }} />`}
                    <${ItemMenu} label=${"more for " + tileWhat(entry)} onRemove=${() => setRemoving([entry])}
                      items=${[...alsoFor([entry]), ...(entry.exists !== false && (entry.kind === "sheet" || entry.kind === "animation")
                        ? [{ id: "assign", label: "add to catalog…", onPick: () => setAssigning(entry) }] : [])]} />`} />`)}
              </div>
              ${pages.hasMore && html`<div class="lib-more" ref=${sentinelRef}>
                <span class="hint">showing ${all.length} of ${pages.total}</span>
                <button class="btn tonal" onClick=${pages.more}>
                  show ${Math.min(PAGE, pages.total - all.length)} more</button>
              </div>`}
              <${KeyHints} scope="library" dock=${bulkBar} />`}`}
    </div>
    ${focused && html`<${LineageDrawer} entry=${focused} onClose=${() => setFocus(null)}
      onOpenSet=${onOpenSet} onOpenRenders=${onOpenRenders} />`}
    </div>
    ${exporting && html`<${ExportDialog} count=${exporting.length} onClose=${() => setExporting(null)}
      onZip=${() => exportZip(exporting)} onFolder=${(folder) => exportFolder(exporting, folder)} />`}
    ${assigning && html`<${AssignDialog} entry=${assigning} onClose=${() => setAssigning(null)}
      onDone=${(slots) => { setAssigning(null); showBanner.done(`assigned to ${plural(slots.length, "slot")} in the catalog`); }} />`}
    ${characterFor && html`<${MakeCharacter} from="library" images=${characterFor} onClose=${() => setCharacterFor(null)}
      onMade=${(made) => { setCharacterFor(null); onCharacter(made); }} />`}
    ${rotating && html`<${RotateDialog} onClose=${() => setRotating(null)}
      source=${{ key: "library:" + rotating.id, name: rotating.label || tileWhat(rotating), library: rotating.id,
        seed: rotating.seed ?? null, thumb: api.library.thumbUrl(rotating.id, 320), step: rotating.label ? tileWhat(rotating) : "" }}
      onBuilt=${onBuilt ? (result) => { setRotating(null); setOpen(null); onBuilt(result); } : null} />`}
    ${removing && html`<${RemoveDialog}
      what=${removing.length === 1 ? `${tileWhat(removing[0])} from the library` : `${removing.length} items from the library`}
      action=${removing.length === 1 ? "remove item" : `remove ${removing.length} items`}
      stays="Only the library's list changes: the files stay where they are on disk."
      onConfirm=${() => remove(removing)} onClose=${() => setRemoving(null)} />`}
    ${open !== null && lightboxItems.length > 0 && html`<${Lightbox} items=${lightboxItems}
      index=${Math.min(open, lightboxItems.length - 1)} onIndex=${setOpen} onClose=${() => setOpen(null)}
      onMark=${(item, change) => marked.apply([item.id], change)}
      editorOf=${(item) => ({ kind: "library", id: item.id })}
      alsoOf=${(item) => alsoFor([item])}
      historyOf=${(item) => ({ kind: "library", id: item.id,
        empty: item.origin ? undefined : "Kept before history was recorded, so where it came from is not known." })}
      knownTags=${counts.tags.map(([tag]) => tag)} />`}
  </div>`;
}
