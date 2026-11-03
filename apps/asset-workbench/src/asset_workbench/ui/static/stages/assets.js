"use strict";

// The assets place (assets canvas 2026-10-31, U1): what the game made and what it keeps, in one
// place. The renders wait *to review*; *keep* saves one to the library at once; *drop* puts one
// aside (restorable, or removed for good). It is the gallery and the library of before: every
// project of the game, every kind (stills, clips, tracks, sheets, animations), narrowed by a
// search the server reads (catalog/library_query.py, shared/assets_search.tsx) and listed a page
// at a time. To review is grouped by run, newest first; by prompt, by look and by sweep lay the
// same tiles out as the gallery did.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useAnswer, useNearEnd } from "../lib/hooks.js";
import { dropHashParam, hashParams, onHashParams, setHashParams, useHashParam } from "../lib/route.js";
import { useBanner } from "../ui/banner.js";
import { IconChecklist, IconChevronDown, IconChevronRight, IconCompass, IconFilm, IconGrid, IconUndo, IconWand, IconX } from "../ui/icons.js";
import { Lightbox } from "../shared/lightbox.js";
import { AssetTile, assetWhat } from "../shared/asset_tile.js";
import { KeyHints } from "../ui/key_hints.js";
import { SelectBox } from "../ui/select.js";
import { Segmented } from "../ui/toggles.js";
import { ChipGroup } from "../ui/chip.js";
import { gridActions, useGridCursor } from "../lib/gridcursor.js";
import { defineKeys } from "../lib/keymap.js";
import { saveBlob } from "../lib/download.js";
import { ExportDialog } from "../shared/exportdialog.js";
import { RemoveDialog } from "../shared/remove_dialog.js";
import { AssignDialog } from "../shared/assign_dialog.js";
import { BuildSheet } from "../shared/handoff.js";
import { ImportSheet } from "./build/framesource.js";
import { MovesDialog } from "./build/moves.js";
import { MakeDialog, fromLibrary, fromRenders } from "../shared/make_dialog.js";
import { RotateDialog } from "../shared/rotate_dialog.js";
import { EditPicturesDialog } from "../shared/edit_pictures.js";
import { CompareView } from "./gallery_compare.js";
import { LookGroups, lookGroups, useLooks } from "./gallery_looks.js";
import { SweepGroups, hasSweeps, sweepGroups } from "./gallery_sweeps.js";
import { toggleTrack } from "../shared/track_player.js";
import { isPicture, mediaOf } from "../shared/pipeline_kind.js";
import { offerPrompt } from "../state/prompt_offer.js";
import { useProgress } from "../state/progress.js";
import * as api from "../lib/api.js";
import { TILE_SIZE_ACTIONS, TileSize, tileClass, tileSizeActions, useTileSize } from "../shared/tilesize.js";
import { usePref } from "../lib/prefs.js";
import { EmptyState, Loading, NoMatch } from "../ui/empty.js";
import { PageHead } from "../ui/page_head.js";
import { CopyFromGame } from "../shared/copy_from_game.js";
import { AssetsSearch, countText, runTitle, valuesOf, withValues } from "../shared/assets_search.js";
import { groupByPrompt } from "../shared/gallery_scope.js";
import { pipelineTitle } from "./generate_tabs.js";
import { ReviewStage } from "./assets_review.js";
import { ShowMenu } from "../shared/show_menu.js";
import { useShown } from "../lib/show_parts.js";
import { t, tn, tw, w } from "../lib/i18n.js";
import { toggled } from "../lib/collections.js";
import { NO_FILTER, tagsOf } from "../shared/filter_bar.js";
import { MarksBulk, merged, useMarked } from "../shared/marks.js";

const PAGE = 120;
const SEARCH_DELAY = 150; // ms of quiet after typing before the server is asked

// The assets' keys (lib/keymap.js): the grid cursor's around its own.
defineKeys("assets", gridActions({
  keep: { keys: ["k", "space"], label: "keep" },
  drop: { keys: ["d"], label: "drop" },
  star: { keys: ["s"], label: "star" },
  select: { keys: ["x"], label: "select" },
  play: { keys: ["p"], label: "play a track" },
  remove: { keys: ["delete", "backspace"], label: "remove" },
  details: { keys: ["enter"], label: "details", fixed: true },
  ...TILE_SIZE_ACTIONS,
}));
const GESTURES = [["click", "select"], ["shift-click", "select a range"]];

export const STATES = [
  ["to_review", w("to review")],
  ["kept", w("kept")],
  ["dropped", w("dropped")],
  ["all", w("all")],
];
const STATE_TERM = { to_review: "state:review", kept: "state:kept", dropped: "state:dropped", all: "state:all" };
const KINDS = [
  { id: "all", label: w("all") },
  { id: "still", label: w("stills") },
  { id: "clip", label: w("clips"), ifAny: true },
  { id: "track", label: w("tracks"), ifAny: true },
  { id: "sheet", label: w("sheets"), ifAny: true },
  { id: "animation", label: w("animations"), ifAny: true },
];
const LAYOUTS = [["grid", w("grid")], ["run", w("by run")], ["prompt", w("by prompt")], ["look", w("by look")], ["sweep", w("by sweep")]];
const SORTS = [["newest", w("newest first")], ["oldest", w("oldest first")], ["starred", w("starred first")]];

const kindOf = (item) => item.kind || "still";
const norm = (path) => String(path || "").replace(/\\/g, "/").replace(/\/+$/, "").toLowerCase();

// The tiles under the run that made them, newest run first; what no run made comes last.
function groupByRun(items) {
  const groups = new Map();
  for (const item of items) {
    const key = item.run || "";
    if (!groups.has(key)) groups.set(key, { id: key, tab: item.tab || null, items: [] });
    groups.get(key).items.push(item);
  }
  return [...groups.values()].sort((a, b) => (!a.id ? 1 : !b.id ? -1 : b.id.localeCompare(a.id)));
}

// The tiles under the prompt that made them, in the order first met.
// The rows fitting `q` in `sort` order, a page at a time (as the library's were).
function usePages(q, sort, showBanner) {
  const key = `${sort}\n${q}`;
  const [page, setPage] = useState({ key: null, entries: null, total: 0 });
  const [tick, setTick] = useState(0);
  const asking = useRef(false);
  useEffect(() => {
    if (q === null) return undefined;
    let current = true;
    const same = page.key === key;
    const run = () =>
      api.assets.search(q, { sort, limit: same ? Math.max(PAGE, (page.entries || []).length) : PAGE })
        .then((d) => current && setPage({ key, entries: d.entries, total: d.total }))
        .catch((e) => { if (current) { setPage({ key, entries: [], total: 0 }); showBanner.error(e); } });
    const timer = setTimeout(run, same || page.key === null ? 0 : SEARCH_DELAY);
    return () => { current = false; clearTimeout(timer); };
  }, [key, tick]);
  const more = () => {
    if (asking.current || page.key !== key || !page.entries || page.entries.length >= page.total) return;
    asking.current = true;
    api.assets.search(q, { sort, limit: PAGE, offset: page.entries.length })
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
    entries: page.key === null || page.key !== key && page.entries === null ? null : page.entries,
    total: page.total,
    hasMore: !!page.entries && page.entries.length < page.total,
    more, setEntries,
    reload: () => setTick((n) => n + 1),
  };
}

const NO_FACETS = {
  total: 0, kinds: {}, projects: [], tabs: [], runs: [], pipelines: [], tags: [], missing: 0,
  states: { to_review: 0, kept: 0, dropped: 0 }, matched: { count: 0, starred: 0, tags: [] },
};

// `folder` is the open project's (its renders are the ones build, compare and edit take);
// `tabNames` names the generate tabs by id; `onChanged` hears that the counts moved (the rail's
// badge); `onBuilt`, `onCatalog` and `onToPrompts` carry a pick on to compose, the catalog and
// the prompts step (the viewer's history opens the frame set an output was built from).
export function AssetsView({ game, folder, tabNames = {}, workflows = [], onChanged, onBuilt, onCatalog, onToPrompts }) {
  const showBanner = useBanner();
  const fail = (e) => showBanner.error(e);
  const track = useProgress();
  // The state, kind, layout, search and sort are in the address (?state=&kind=&q=&sort=&layout=&item=).
  const asked = hashParams();
  // With no state asked for it opens on what waits (below); an old ?image= link on every state.
  const [state, setState] = useState(STATES.some(([id]) => id === asked.state) ? asked.state
    : asked.image ? "all" : null);
  // The gallery's ?image=<id> named a render, whose asset has its id.
  useEffect(() => { if (asked.image) setHashParams({ image: null, item: asked.image }); }, []);
  const [kind, setKind] = useState(asked.kind || "all");
  const [query, setQuery] = useState(asked.q || "");
  const [sort, setSort] = useState(SORTS.some(([id]) => id === asked.sort) ? asked.sort : "newest");
  const [layout, setLayout] = usePref("assets.layout", "run", { valid: (l) => LAYOUTS.some(([id]) => id === l) });
  const [tiles, setTiles] = useTileSize("assets", "global");
  // What a tile says here (show…, or settings › gallery's defaults).
  const parts = useShown("tiles", "assets").on;
  const [copying, setCopying] = useState(false);
  const [revision, setRevision] = useState(0);
  const changed = () => { setRevision((n) => n + 1); if (onChanged) onChanged(); };

  // What every pick narrows by apart from the state (its counts are the segments'), then the state.
  const narrowing = [query.trim(), kind !== "all" && `kind:${kind}`].filter(Boolean).join(" ");
  const [facets] = useAnswer(() => api.assets.facets(narrowing), [narrowing, revision], { delay: SEARCH_DELAY, onError: fail });
  // With none asked for, the place opens on what waits for review, else on what is kept.
  useEffect(() => {
    if (state === null && facets) setState(facets.states.to_review > 0 ? "to_review" : "kept");
  }, [state, !!facets]);
  const wrote = useRef(/** @type {Record<string, string | null>} */ ({}));
  useEffect(() => {
    const params = { state, kind: kind === "all" ? null : kind, q: query || null, sort: sort === "newest" ? null : sort };
    wrote.current = params;
    setHashParams(params);
  }, [state, kind, query, sort]);
  // An address written from outside while the place is open (a toast's "review N →", an old link,
  // Back) is followed. It is told apart as it changes: what this page wrote itself is what it
  // last wrote, so typing ahead of the address is never undone.
  useEffect(() => onHashParams(() => {
    const now = hashParams();
    const outside = (key) => (now[key] ?? null) !== (wrote.current[key] ?? null);
    if (outside("state") && STATES.some(([id]) => id === now.state)) setState(now.state);
    if (outside("kind")) setKind(now.kind || "all");
    if (outside("q")) setQuery(now.q || "");
    if (outside("sort")) setSort(SORTS.some(([id]) => id === now.sort) ? now.sort : "newest");
  }), []);
  const searched = state === null ? null : [narrowing, STATE_TERM[state]].filter(Boolean).join(" ");
  const pages = usePages(searched, sort, showBanner);
  const [held] = useAnswer(() => api.library.collections(), [revision], { onError: fail });
  const collections = held ? held.collections : [];

  const all = pages.entries || [];
  const counts = facets || NO_FACETS;
  // The kinds, pipelines and the search's offers count within the state shown (the segments
  // count within everything else).
  const inState = state === null ? null : [query.trim(), STATE_TERM[state]].filter(Boolean).join(" ");
  const [stateFacets] = useAnswer(() => (inState === null ? Promise.resolve(null) : api.assets.facets(inState)),
    [inState, revision], { delay: SEARCH_DELAY, onError: fail });
  const inCounts = stateFacets || counts;
  const mark = (ids, change) => api.assets.mark(ids, change).then((r) => { changed(); return r; });
  const marked = useMarked(all, pages.setEntries, mark, showBanner, useState(NO_FILTER));
  const shown = marked.shown;
  const here = (item) => !!item.render_id && !!folder && norm(item.project_path) === norm(folder);
  // A row as the render routes take it (build, compare, edit, the viewer's history): its render's id.
  const asRender = (item) => ({ ...item, id: item.render_id, src: api.library.imageUrl(item.id) });
  // Each of this project's renders' border check (services/backgrounds.py), by render id: a busy
  // one keys badly in edit, so its tile says so. Asked again as the renders change.
  const [backgrounds, setBackgrounds] = useState({});
  const renderKey = all.filter(here).map((item) => item.render_id).join(",");
  useEffect(() => {
    if (!renderKey) return;
    api.generate.backgrounds().then((d) => setBackgrounds(d.backgrounds)).catch(() => {});
  }, [renderKey]);
  const busyOf = (item) => (here(item) ? backgrounds[item.render_id] : null);
  // Each tile wears the pipeline that made it while what is shown came from more than one.
  const pipelineOf = (item) => (item.params && item.params.workflow) || null;
  const badged = new Set(shown.map(pipelineOf).filter(Boolean)).size > 1;

  // The layouts: by run, by prompt, by look and by sweep lay out what is loaded.
  const looks = useLooks((moved) => pages.setEntries((now) => merged(now, moved)));
  const runs = layout === "run" ? groupByRun(shown) : null;
  // "By prompt" lays the renders out under the prompt row that made them (a render's
  // prompt_index); takes from before the prompt was edited stay folded until asked for.
  const prompts = layout === "prompt" ? groupByPrompt(shown) : null;
  const [unfolded, setUnfolded] = useState(() => new Set());
  const toggleEarlier = (index) => setUnfolded((set) => toggled(set, index));
  const sweeps = layout === "sweep" && hasSweeps(shown) ? sweepGroups(shown) : null;
  const laid = layout === "look" ? lookGroups(looks.looks, shown) : null;
  const ordered = runs ? runs.flatMap((g) => g.items)
    : prompts ? prompts.flatMap((g) => (unfolded.has(g.index) ? [...g.items, ...g.earlier] : g.items))
    : sweeps ? [...sweeps.groups.flatMap((g) => g.items), ...sweeps.ungrouped]
    : laid ? [...laid.groups.flatMap((g) => g.items), ...laid.ungrouped]
    : shown;

  // ---- keep, drop, back to review ----------------------------------------------------
  // `quiet` says nothing on the way (the review stage keeps its own count).
  const setStateOf = (chosen, next, { quiet = false } = {}) => {
    const ids = chosen.map((item) => item.id);
    if (!ids.length) return Promise.resolve(false);
    const call = next === "kept" && ids.length > 1
      ? track(t("keeping"), (id) => api.assets.state(ids, next, id), { stage: "keep" })
      : api.assets.state(ids, next);
    return call.then((r) => {
      if (r && r.cancelled) return false;
      const moved = new Set(r.changed);
      pages.setEntries((now) => now.map((item) => (moved.has(item.id) ? { ...item, state: next } : item)));
      const notes = (r.notes || []).join("; ");
      if (quiet) { if (notes) showBanner(notes); }
      else if (next === "kept") showBanner.done(tn(moved.size, "kept {n}", "kept {n}") + (notes ? ` · ${notes}` : ""));
      else if (next === "dropped") showBanner(tn(moved.size, "dropped {n}", "dropped {n}"));
      else showBanner(tn(moved.size, "{n} back to review", "{n} back to review"));
      if (!quiet) changed();
      return true;
    }).catch((e) => { fail(e); return false; });
  };
  const toggleKeep = (item) => setStateOf([item], item.state === "kept" ? "to_review" : "kept");
  const toggleDrop = (item) => setStateOf([item], item.state === "dropped" ? "to_review" : "dropped");
  const keepAll = (items) => setStateOf(items.filter((i) => i.state !== "kept"), "kept");

  // Removed for good: a render's file goes; a kept file is only forgotten.
  const [removing, setRemoving] = useState(null);
  const removeWhat = (chosen) => (chosen.every((item) => item.render_id && item.state !== "kept")
    ? (chosen.length === 1 ? t("this render") : tn(chosen.length, "{n} renders", "{n} renders"))
    : chosen.length === 1 ? assetWhat(chosen[0]) : countText(chosen.length));
  const remove = (chosen) => {
    const ids = chosen.map((item) => item.id);
    return api.assets.remove(ids).then((r) => {
      marked.deselect(ids);
      pages.setEntries((now) => now.filter((item) => !ids.includes(item.id)));
      // The viewer moves on to the one that took the removed one's place.
      const rest = ordered.filter((item) => !ids.includes(item.id));
      if (open !== null && !rest.length) setOpen(null);
      else if (open !== null) {
        const next = Math.min(open, rest.length - 1);
        setOpenState(next);
        setHashParams({ item: rest[next].id });
      }
      const stuck = r.left || [];
      showBanner(tn(r.removed.length, "removed {n} for good", "removed {n} for good") +
        (stuck.length ? " · " + t("could not delete {files}", { files: stuck.join(", ") }) : ""),
        { kind: stuck.length ? "error" : "done" });
      changed();
      pages.reload();
      return true;
    }).catch((e) => { fail(e); return false; });
  };

  // ---- on to compose, the catalog, an edit, a comparison -------------------------------
  const [building, setBuilding] = useState(null);
  const [extracting, setExtracting] = useState(null);
  const [makingFor, setMakingFor] = useState(null);
  const [editing, setEditing] = useState(null);
  const [rotating, setRotating] = useState(null);
  const [moving, setMoving] = useState(null);
  const [comparing, setComparing] = useState(null);
  const [exporting, setExporting] = useState(null);
  const [assigning, setAssigning] = useState(null);
  // Leaves out what `ok` refuses, saying why in the banner; the rest goes on, or nothing does.
  const only = (chosen, ok, why) => {
    const taken = chosen.filter(ok);
    const left = chosen.length - taken.length;
    if (left) showBanner(taken.length ? tn(left, "{n} left out: {why}", "{n} left out: {why}", { why }) : why);
    return taken;
  };
  const toBuild = (chosen) => {
    const renders = only(chosen, here, t("only this project's renders build a frame set"));
    const pictures = renders.filter(isPicture);
    const clips = renders.filter((item) => mediaOf(item) === "video");
    if (!pictures.length && clips.length === 1) { setExtracting(asRender(clips[0])); return true; }
    const taken = only(renders, isPicture, t("a frame set is made of pictures; choose a clip on its own to extract its frames"));
    if (taken.length) setBuilding(taken.map(asRender));
    return taken.length > 0;
  };
  const toCatalog = (chosen) => {
    const pictures = only(chosen, isPicture, t("the catalog takes pictures"));
    if (pictures.length) setMakingFor(pictures);
    return pictures.length > 0;
  };
  const toEdit = (chosen) => {
    const pictures = only(only(chosen, here, t("an edit takes this project's renders")), isPicture, t("an edit takes pictures"));
    if (pictures.length) setEditing(pictures.map(asRender));
    return pictures.length > 0;
  };
  const toCompare = (chosen) => setComparing(chosen.map((item) => item.id));
  const alsoFor = (chosen) => [
    ...(chosen.every((i) => here(i) && isPicture(i)) ? [{ id: "edit", label: t("edit with a pipeline…"), icon: html`<${IconWand} size="md" />`, onPick: () => toEdit(chosen) }] : []),
    ...(chosen.length === 1 && isPicture(chosen[0]) ? [{ id: "rotate", label: t("change view…"), icon: html`<${IconCompass} size="md" />`, onPick: () => setRotating(chosen[0]) }] : []),
    ...(chosen.length === 1 && isPicture(chosen[0]) ? [{ id: "moves", label: t("make moves…"), icon: html`<${IconFilm} size="md" />`, onPick: () => setMoving(chosen[0]) }] : []),
    ...(chosen.every(isPicture) && onCatalog ? [{ id: "catalog", label: t("add to the catalog…"), icon: html`<${IconChecklist} size="md" />`, onPick: () => toCatalog(chosen) }] : []),
    ...(chosen.length === 1 && chosen[0].state === "kept" && (chosen[0].kind === "sheet" || chosen[0].kind === "animation")
      ? [{ id: "assign", label: t("add to catalog…"), icon: html`<${IconChecklist} size="md" />`, onPick: () => setAssigning(chosen[0]) }] : []),
    ...(chosen.length === 1 ? [{ id: "drop", label: chosen[0].state === "dropped" ? t("restore") : t("drop"),
      icon: chosen[0].state === "dropped" ? html`<${IconUndo} size="md" />` : html`<${IconX} size="md" />`, onPick: () => toggleDrop(chosen[0]) }] : []),
  ];
  const moreLike = (item) => {
    if (!item.prompt) { showBanner.error(t("this image has no recorded prompt to render again")); return; }
    offerPrompt({ label: t("More like seed {seed}", { seed: item.seed ?? "" }), prompt: item.prompt });
    if (onToPrompts) onToPrompts();
  };
  const exportZip = (chosen) => api.library.exportZip(chosen.map((item) => item.id))
    .then((blob) => { saveBlob(blob, "assets.zip"); showBanner.done(t("exported {what} as assets.zip", { what: countText(chosen.length) })); return true; })
    .catch((e) => { fail(e); return false; });
  const exportFolder = (chosen, to) => api.library.exportFolder(chosen.map((item) => item.id), to)
    .then((r) => { showBanner.done(t("copied {what} to {folder}", { what: countText(r.written), folder: r.folder })); return true; })
    .catch((e) => { fail(e); return false; });
  // A contact sheet is drawn from this project's rendered pictures; the rest is left out.
  const exportContact = (chosen, knobs) => {
    const pictures = only(only(chosen, here, t("a contact sheet takes this project's renders")), isPicture, t("a contact sheet takes pictures"));
    if (!pictures.length) return Promise.resolve(false);
    return api.generate.exportContact(pictures.map((item) => item.render_id), knobs)
      .then((blob) => {
        saveBlob(blob, "contact-sheet.png");
        showBanner.done(t("saved contact-sheet.png with {what}", { what: tn(pictures.length, "{n} image", "{n} images") }));
        return true;
      })
      .catch((e) => { fail(e); return false; });
  };

  // ---- the viewer ---------------------------------------------------------------------
  const [open, setOpenState] = useState(null);
  const itemParam = useHashParam("item");
  const setOpen = (index) => {
    if (index === null && dropHashParam("item")) return;
    setOpenState(index);
    if (index === null) return;
    if (index >= ordered.length - 2) pages.more();
    const id = ordered[Math.min(index, ordered.length - 1)]?.id;
    setHashParams({ item: id ?? null }, { push: open === null && id != null });
  };
  const orderKey = ordered.map((item) => item.id).join(",");
  const openId = open === null ? null : ordered[Math.min(open, ordered.length - 1)]?.id ?? null;
  useEffect(() => {
    if (itemParam === openId) return;
    if (itemParam === null) { setOpenState(null); return; }
    const index = ordered.findIndex((item) => item.id === itemParam);
    if (index >= 0) setOpenState(index);
    else if (pages.hasMore) pages.more();
  }, [itemParam, orderKey]);
  // A render held here is shown from its render (the clip player reads its frames there).
  const srcOf = (item) => (here(item) ? api.generate.imageUrl(item.render_id) : api.library.imageUrl(item.id));
  const lightboxItems = open === null ? [] : ordered.map((item) => ({ ...item, src: srcOf(item) }));
  const at = Math.min(open ?? 0, lightboxItems.length - 1);
  // A render held here is its own history, kept or not (keeping it made no new item); what was
  // kept from elsewhere, or made here (a sheet), has the library's.
  const historyOf = (item) => (here(item) ? { kind: "render", id: item.render_id }
    : { kind: "library", id: item.id, empty: item.origin ? undefined : t("Kept before history was recorded, so where it came from is not known.") });

  // ---- the grid -------------------------------------------------------------------------
  const sentinelRef = useRef(null);
  useNearEnd(sentinelRef, pages.more, pages.hasMore);
  const batches = { limit: ordered.length, held: pages.hasMore ? pages.total - all.length : 0, more: pages.more, sentinelRef };
  const selectedNow = useRef([]);
  selectedNow.current = marked.bulk.items;
  const dialogOpen = open !== null || building || extracting || exporting || comparing || removing || makingFor || editing || rotating || moving || assigning;
  const onButton = (event) => !!event.target && /^(BUTTON|A)$/.test(event.target.tagName);
  const under = (i) => (i === null ? null : ordered[i]);
  const { cursor, setCursor, gridRef } = useGridCursor({
    count: ordered.length, active: !dialogOpen, batches, onEscape: marked.bulk.onClear, scope: "assets",
    on: {
      ...tileSizeActions(tiles, setTiles),
      remove: (event, i) => {
        const chosen = selectedNow.current.length ? selectedNow.current : i === null ? [] : [ordered[i]];
        if (!chosen.length) return false;
        event.preventDefault();
        setRemoving(chosen);
      },
      keep: (event, i) => {
        const item = under(i);
        if (!item || (event.key === " " && onButton(event))) return false;
        event.preventDefault();
        toggleKeep(item);
      },
      drop: (event, i) => { const item = under(i); if (!item) return false; toggleDrop(item); },
      star: (event, i) => { const item = under(i); if (!item) return false; marked.apply([item.id], { starred: !item.starred }); },
      select: (event, i) => { const item = under(i); if (!item) return false; marked.toggleSelected(item.id); },
      play: (event, i) => { const item = under(i); if (!item) return false; toggleTrack(item.id); },
      details: (event, i) => { if (!under(i) || onButton(event)) return false; setOpen(i); },
    },
  });
  const lastClicked = useRef(null);
  const clickTile = (event, item, i) => {
    const from = lastClicked.current === null ? -1 : ordered.findIndex((x) => x.id === lastClicked.current);
    if (event.shiftKey && from >= 0) {
      const [lo, hi] = from < i ? [from, i] : [i, from];
      marked.selectMany(ordered.slice(lo, hi + 1).map((x) => x.id));
    } else marked.toggleSelected(item.id);
    lastClicked.current = item.id;
    setCursor(i);
  };
  const tile = (item, i) => html`<${AssetTile} key=${item.id} item=${item} at=${i} cursor=${i === cursor}
    src=${api.library.thumbUrl(item.id, 320)} playSrc=${api.library.imageUrl(item.id)}
    parts=${parts} tabName=${(tab) => tabNames[tab] || tab}
    className=${"asset-" + (item.state || "kept")}
    kept=${item.state === "kept"} selected=${marked.selected.has(item.id)}
    onClick=${(e) => clickTile(e, item, i)}
    overlay=${html`${item.state === "to_review" && html`<span class="review-dot" title=${t("to review")}></span>`}
      ${parts.has("pipeline") && badged && pipelineOf(item) && html`<span class="pipeline-badge" title=${pipelineOf(item)}>${pipelineTitle(workflows, pipelineOf(item))}</span>`}
      ${busyOf(item) && busyOf(item).busy && html`<span class="busy-badge"
        title=${t("busy background: {n}% of the border is off its main colour, so edit's sampled key will leave some of it",
          { n: Math.round(busyOf(item).off * 100) })}>${t("busy bg")}</span>`}`}
    onStar=${() => marked.apply([item.id], { starred: !item.starred })}
    onKeep=${() => toggleKeep(item)}
    onOpen=${() => setOpen(ordered.indexOf(item))}
    target=${{ kind: "library", id: item.id }} menu=${alsoFor([item])} onRemove=${() => setRemoving([item])} />`;
  const grid = (items) => html`<div class="gallery-grid">${items.map((item) => tile(item, ordered.indexOf(item)))}</div>`;
  const groupHead = (title, items, lead = null, extra = null) => html`<div class="group-head">
    ${lead}<span class="group-text">${title}</span>
    <span class="hint">${countText(items.length)}</span>
    ${extra}
    <span class="grow"></span>
    ${items.some((i) => i.state !== "kept") && html`<button type="button" class="btn text small"
      onClick=${() => keepAll(items)}>${t("keep these {n}", { n: items.filter((i) => i.state !== "kept").length })}</button>`}
  </div>`;

  const bulkBar = html`<${MarksBulk} marked=${marked}
    allKept=${marked.bulk.items.length > 0 && marked.bulk.items.every((i) => i.state === "kept")}
    onKeep=${(chosen) => setStateOf(chosen, chosen.every((i) => i.state === "kept") ? "to_review" : "kept")}
    onCompare=${toCompare}
    onExport=${setExporting}
    onCatalog=${onCatalog ? toCatalog : undefined}
    onRotate=${(item) => (isPicture(item) ? setRotating(item) : showBanner(t("change view takes a picture")))}
    onMoves=${(item) => (isPicture(item) ? setMoving(item) : showBanner(t("make moves takes a picture")))}
    onEdit=${toEdit}
    onBuild=${onBuilt ? toBuild : undefined}
    onDelete=${setRemoving} />`;

  const kindCount = (id) => (id === "all" ? Object.values(inCounts.kinds).reduce((a, b) => a + b, 0) : inCounts.kinds[id] || 0);
  const waiting = counts.states.to_review;
  const notKept = shown.filter((i) => i.state !== "kept");
  const pipelines = valuesOf(query, "pipeline");
  const totalAll = counts.states.to_review + counts.states.kept + counts.states.dropped;
  const clearAll = () => { setQuery(""); setKind("all"); marked.setFilter(NO_FILTER); };
  const saveCollection = (name) => api.library.saveCollection(name, query.trim())
    .then((r) => { showBanner(t("saved the search “{name}”", { name: r.collection.name })); changed(); return true; })
    .catch((e) => { fail(e); return false; });
  // The review stage (U2) is in the address (?review=1), so a toast's link opens it and Back
  // leaves it; the assets are read again on the way out.
  const reviewing = useHashParam("review") === "1";
  const closeReview = () => {
    dropHashParam("review");
    changed();
    pages.reload();
  };
  const dropCollection = (c) => api.library.removeCollection(c.id).then(changed).catch(fail);

  return html`<div class="stage assets">
    <${PageHead} title=${t("assets")} hint=${t("what {game} made and keeps", { game: game || t("this game") })}
      count=${tn(waiting, "{n} to review", "{n} to review") + " · " + tn(counts.states.kept, "{n} kept", "{n} kept")}>
      <button type="button" class="btn tonal small" onClick=${() => setCopying(true)}>${t("copy from another game…")}</button>
      <button type="button" class="btn tonal small" disabled=${notKept.length === 0}
        onClick=${() => keepAll(shown)}>${t("keep shown ({n})", { n: notKept.length })}</button>
      <button type="button" class="btn filled small review-open" disabled=${waiting === 0}
        title=${t("one at a time: k keeps, x drops, → skips")}
        onClick=${() => setHashParams({ review: "1" }, { push: true })}>${tn(waiting, "review {n} →", "review {n} →")}</button>
    <//>
    ${reviewing && html`<${ReviewStage} query=${[narrowing, "state:review"].filter(Boolean).join(" ")} sort=${sort}
      srcOf=${srcOf} onState=${(item, next) => setStateOf([item], next, { quiet: true })}
      onStar=${(item) => api.assets.mark([item.id], { starred: !item.starred }).catch(fail)}
      onClose=${closeReview} onError=${fail} />`}
    ${copying && html`<${CopyFromGame} kind="library" onCopied=${() => { changed(); pages.reload(); }}
      onClose=${() => setCopying(false)} />`}
    <div class="stage-body">
      ${facets === null || state === null
        ? html`<${Loading}>${t("reading the assets…")}<//>`
        : totalAll === 0 && narrowing === ""
        ? html`<${EmptyState} icon=${IconGrid} title=${t("nothing made yet")}>${t("Render in generate; what it makes waits here for review, and what you keep is saved.")}<//>`
        : html`
          <div class="fbar assets-facets" role="group" aria-label=${t("assets filters")}>
            <div class="fbar-row">
              <${Segmented} label=${t("review state")} value=${state} onChange=${(s) => { setState(s); marked.bulk.onClear(); }}
                options=${STATES.map(([id, label]) => ({ value: id, label: html`${tw(label)} <span class="mono">${
                  id === "all" ? totalAll : counts.states[id]}</span>` }))} />
              <span class="fbar-sep"></span>
              <${ChipGroup} className="lib-kinds" label=${t("kind")} value=${kind} onChange=${setKind}
                options=${KINDS.filter((k) => !k.ifAny || kindCount(k.id) > 0 || kind === k.id)
                  .map((k) => ({ value: k.id, label: tw(k.label), count: kindCount(k.id) }))} />
              ${inCounts.pipelines.length > 1 && html`<span class="fbar-sep"></span>
                <${SelectBox} variant="chip" multiple searchable label=${t("pipeline")} placeholder=${t("any pipeline")} value=${pipelines}
                  options=${inCounts.pipelines.map(([name, n]) => ({ value: name, label: name, detail: countText(n) }))}
                  onChange=${(e) => setQuery(withValues(query, "pipeline", e.currentTarget.value))} />`}
            </div>
            <div class="fbar-row">
              <${AssetsSearch} value=${query} onChange=${setQuery} facets=${inCounts} tabNames=${tabNames}
                collections=${collections} onSave=${saveCollection} onRemove=${dropCollection} />
              <div class="lib-pick"><span>${t("sort")}</span>
                <${SelectBox} label=${t("sort")} value=${sort} onChange=${(e) => setSort(e.currentTarget.value)}
                  options=${SORTS.map(([id, label]) => [id, tw(label)])} /></div>
              <${ShowMenu} place="assets" />
              <${TileSize} value=${tiles} onChange=${setTiles} />
              <${Segmented} label=${t("layout")} value=${layout} onChange=${setLayout}
                options=${LAYOUTS.filter(([id]) => id !== "sweep" || hasSweeps(shown) || layout === "sweep").map(([id, label]) => [id, tw(label)])} />
            </div>
          </div>
          ${pages.entries === null
            ? html`<${Loading}>${t("reading the assets…")}<//>`
            : shown.length === 0
            ? html`${bulkBar}<${NoMatch} onClear=${clearAll}>${state === "to_review"
                ? t("Nothing waits for review here.") : t("Nothing here fits.")}<//>`
            : html`<div ref=${gridRef} class=${tileClass(tiles)}>
                ${runs
                  ? runs.map((g) => html`<section class="prompt-group run-group" key=${g.id || "none"} aria-label=${runTitle(g.id, g.tab, tabNames)}>
                      ${groupHead(runTitle(g.id, g.tab, tabNames), g.items)}${grid(g.items)}</section>`)
                  : prompts
                  ? prompts.map((g) => html`<section class="prompt-group" key=${g.index ?? "none"}>
                      ${groupHead(g.prompt || t("no prompt"), g.items, html`<span class="group-num">${g.index === null ? t("no prompt") : t("prompt {n}", { n: g.index + 1 })}</span>`,
                        g.index !== null && html`<button type="button" class="btn text small"
                          onClick=${() => moreLike(g.items[g.items.length - 1])}>${t("more like this")}</button>`)}${grid(g.items)}
                      ${g.earlier.length > 0 && html`<button type="button" class="group-earlier"
                        aria-expanded=${unfolded.has(g.index)} onClick=${() => toggleEarlier(g.index)}>
                        ${unfolded.has(g.index) ? html`<${IconChevronDown} size="sm" />` : html`<${IconChevronRight} size="sm" />`}
                        ${t("earlier take, before the prompt was edited")} · ${tn(g.earlier.length, "{n} image", "{n} images")}</button>`}
                      ${unfolded.has(g.index) && g.earlier.length > 0 && grid(g.earlier)}</section>`)
                  : sweeps
                  ? html`<${SweepGroups} laid=${sweeps} isDrawn=${() => true} tile=${tile} ordered=${ordered} />`
                  : laid
                  ? html`<${LookGroups} state=${looks} shown=${shown} laid=${laid} tile=${tile} ordered=${ordered}
                      selected=${marked.selected} onClear=${marked.bulk.onClear} onKeep=${keepAll}
                      onBuild=${onBuilt ? toBuild : undefined} onCatalog=${onCatalog ? toCatalog : undefined} />`
                  : grid(shown)}
                ${pages.hasMore && html`<div class="lib-more" ref=${sentinelRef}>
                  <span class="hint">${t("showing {n} of {total}", { n: all.length, total: pages.total })}</span>
                  <button class="btn tonal" onClick=${pages.more}>${t("show {n} more", { n: Math.min(PAGE, pages.total - all.length) })}</button>
                </div>`}
              </div>
              <${KeyHints} scope="assets" keys=${GESTURES} dock=${bulkBar} />`}`}
    </div>
    ${exporting && html`<${ExportDialog} count=${exporting.length} onClose=${() => setExporting(null)}
      onZip=${() => exportZip(exporting)} onFolder=${(to) => exportFolder(exporting, to)}
      onContact=${(knobs) => exportContact(exporting, knobs)}
      onBuild=${onBuilt ? () => toBuild(exporting) : undefined} />`}
    ${comparing && html`<${CompareView} items=${all.filter((item) => comparing.includes(item.id)).map((item) => ({ ...item, src: api.library.imageUrl(item.id) }))}
      kept=${new Set(all.filter((item) => item.state === "kept").map((item) => item.id))} onClose=${() => setComparing(null)}
      onKeep=${(item, keep) => setStateOf([item], keep ? "kept" : "to_review")}
      onStar=${(item) => marked.apply([item.id], { starred: !item.starred })} />`}
    ${removing && html`<${RemoveDialog}
      what=${removeWhat(removing)}
      action=${removing.length === 1 ? t("remove for good") : t("remove {n} for good", { n: removing.length })}
      stays=${t("A render's file is deleted from the game's renders folder. A file kept from elsewhere stays on disk; only the list forgets it.")}
      onConfirm=${() => remove(removing)} onClose=${() => setRemoving(null)} />`}
    ${building && html`<${BuildSheet} images=${building} onClose=${() => setBuilding(null)}
      onBuilt=${(result, then) => { setBuilding(null); onBuilt(result, then); }} />`}
    ${extracting && html`<${ImportSheet} render=${extracting} onClose=${() => setExtracting(null)}
      onDone=${(result, stage = "pick") => { setExtracting(null); onBuilt(result, stage); }} />`}
    ${makingFor && html`<${MakeDialog} pictures=${[
        ...fromRenders(makingFor.filter((i) => here(i) && i.state !== "kept").map(asRender)),
        ...fromLibrary(makingFor.filter((i) => !(here(i) && i.state !== "kept"))),
      ]} onClose=${() => setMakingFor(null)}
      onMade=${(made) => { setMakingFor(null); onCatalog(made); }} />`}
    ${editing && html`<${EditPicturesDialog} pictures=${editing} onClose=${() => setEditing(null)} />`}
    ${assigning && html`<${AssignDialog} entry=${assigning} onClose=${() => setAssigning(null)}
      onDone=${(slots) => { setAssigning(null); showBanner.done(tn(slots.length, "assigned to {n} slot in the catalog", "assigned to {n} slots in the catalog")); }} />`}
    ${rotating && html`<${RotateDialog} onClose=${() => setRotating(null)}
      source=${here(rotating) && rotating.state !== "kept"
        ? { key: rotating.render_id, name: rotating.label || assetWhat(rotating), render: rotating.render_id, seed: rotating.seed ?? null,
          thumb: api.library.thumbUrl(rotating.id, 320), step: rotating.label ? assetWhat(rotating) : "" }
        : { key: "library:" + rotating.id, name: rotating.label || assetWhat(rotating, { seed: false }), library: rotating.id,
          seed: rotating.seed ?? null, thumb: api.library.thumbUrl(rotating.id, 320), step: "" }} />`}
    ${moving && html`<${MovesDialog} onClose=${() => setMoving(null)}
      onOpen=${onBuilt ? (result, stage) => { setMoving(null); onBuilt({ notes: [], ...result }, stage); } : null}
      source=${here(moving) && moving.state !== "kept"
        ? { key: moving.render_id, name: moving.label || assetWhat(moving), render: moving.render_id, seed: moving.seed ?? null,
          thumb: api.library.thumbUrl(moving.id, 320), step: moving.label ? assetWhat(moving) : "" }
        : { key: "library:" + moving.id, name: moving.label || assetWhat(moving, { seed: false }), library: moving.id,
          seed: moving.seed ?? null, thumb: api.library.thumbUrl(moving.id, 320), step: "" }} />`}
    ${open !== null && lightboxItems.length > 0 && html`<${Lightbox} items=${lightboxItems} index=${at} place="assets"
      onIndex=${setOpen} onClose=${() => setOpen(null)}
      onKeep=${(item) => toggleKeep(item)} kept=${lightboxItems[at].state === "kept"}
      onMore=${moreLike}
      onDelete=${(item) => setRemoving([item])}
      historyOf=${historyOf}
      editorOf=${(item) => ({ kind: "library", id: item.id })}
      alsoOf=${(item) => alsoFor([item])}
      onMark=${(item, change) => marked.apply([item.id], change)}
      suggestOf=${(item) => ({ library_id: item.id })}
      onBuildClip=${(item, range) => { if (!here(item)) { showBanner(t("only this project's renders build a frame set")); return; } setOpen(null); setExtracting({ ...asRender(item), range }); }}
      onFrameSaved=${() => { showBanner.done(t("saved the frame; it waits for review")); changed(); pages.reload(); }}
      knownTags=${[...new Set([...counts.tags.map(([tag]) => tag), ...all.flatMap(tagsOf)])]} />`}
  </div>`;
}
