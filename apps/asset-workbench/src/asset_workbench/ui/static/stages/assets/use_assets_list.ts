// What the assets place lists: the search the address holds, the counts, the rows a page at a time,
// their marks, how they are laid out, and which of them are this project's renders.

import { useContext, useEffect, useMemo, useRef, useState } from "../../vendor/hooks.module.js";
import { useAnswer, SEARCH_DELAY } from "../../lib/hooks.js";
import { useBanner } from "../../ui/banner.js";
import type { ToastWhat } from "../../ui/banner.js";
import * as api from "../../lib/api.js";
import { usePref } from "../../lib/prefs.js";
import { useShown } from "../../lib/show_parts.js";
import { useTileSize } from "../../shared/tilesize.js";
import { GROUP_MOST, withValues } from "../../shared/assets_search_model.js";
import { NO_FILTER } from "../../shared/filter_bar.js";
import { merged, useMarked } from "../../shared/marks.js";
import type { MarkChange } from "../../shared/marks.js";
import { useLooks } from "../gallery_looks.js";
import { toggled } from "../../lib/collections.js";
import { sortedRows } from "../../lib/table_sort.js";
import type { TableSort } from "../../lib/table_sort.js";
import { useDetailsPane } from "../../ui/details_pane.js";
import { STATE_TERM, OFFERED_GROUPS, columnValue, facetsOf, hereIn, saysOwn, isLayout, isView, laidOut } from "./assets_model.js";
import type { ColumnNames } from "./assets_model.js";
import type { Entry, Layout, View } from "./assets_model.js";
import { useAddress, useOpeningState } from "./use_address.js";
import type { Address } from "./use_address.js";
import { useBeside } from "./beside.js";
import type { Beside } from "./beside.js";
import { usePages } from "./use_pages.js";
import { JobContext } from "../../state/progress_context.js";
import { ENDED } from "../../state/progress_model.js";

// What each kind chip and *from disk* count: what a pick of it would show, so within the search and
// the state shown, without the search's own say of the kind.
function useFoundCounts({ state, query }: Address, revision: number, fail: (error: unknown) => void) {
  const within = state === null ? null
    : [withValues(query, "kind", []).trim(), !saysOwn(query, "state") && STATE_TERM[state]].filter(Boolean).join(" ");
  const [found] = useAnswer(() => (within === null ? Promise.resolve(null) : api.assets.facets(within, { of: ["kinds", "marks"] })),
    [within, revision], { delay: SEARCH_DELAY, onError: fail });
  return facetsOf(found);
}

// The counts (for every state, and within the state shown), the saved searches, and the rows.
function useAssetsQuery(address: Address, revision: number, fail: (error: unknown) => void) {
  const showBanner = useBanner();
  const { state, kind, query, sort } = address;
  // What every pick narrows by apart from the state (its counts are the segments'), then the state.
  const narrowing = [query.trim(), kind !== "all" && !saysOwn(query, "kind") && `kind:${kind}`].filter(Boolean).join(" ");
  // Before anything is shown a failure is the place's to say (assets.tsx); after, a toast.
  const asked = useAnswer(() => api.assets.facets(narrowing, { of: ["states"] }), [narrowing, revision], { delay: SEARCH_DELAY, onErrorShown: fail });
  const facets = asked.answer;
  useOpeningState(address, facets && facetsOf(facets));
  const searched = state === null ? null : [narrowing, !saysOwn(query, "state") && STATE_TERM[state]].filter(Boolean).join(" ");
  const pages = usePages(searched, sort, showBanner);
  const [held] = useAnswer(() => api.library.collections(), [revision], { onError: fail });
  // The pipelines and the search's offers count within the state shown, whatever is searched, so a
  // tick never takes the others away (the segments and the kinds count within the search); the tags a picture may be given are every state's.
  const inState = state === null ? null : STATE_TERM[state];
  const [offered] = useAnswer(() => (inState === null ? Promise.resolve(null) : api.assets.facets(inState, { of: OFFERED_GROUPS, top: GROUP_MOST })),
    [inState, revision], { onError: fail });
  const [tagged] = useAnswer(() => api.assets.facets(null, { of: ["tags"], top: GROUP_MOST }), [revision], { onError: fail });
  const foundCounts = useFoundCounts(address, revision, fail);
  return {
    narrowing, scope: searched ?? "", facets, failed: facets === null ? asked.error : null, reread: asked.reload, counts: facetsOf(facets), inCounts: facetsOf(offered),
    foundCounts,
    knownTags: facetsOf(tagged).tags.map(([tag]) => tag),
    pages, collections: held ? held.collections : [],
  };
}

// Each of this project's renders' border check (features/make/backgrounds.py), by render id: a busy
// one keys badly in edit, so its tile says so. Asked again as the renders change.
function useBackgrounds(all: Entry[], isHere: (item: Entry) => boolean) {
  const [backgrounds, setBackgrounds] = useState<Answer<"checkBackgrounds">["backgrounds"]>({});
  const renderKey = all.filter(isHere).map((item) => item.render_id).join(",");
  useEffect(() => {
    if (!renderKey) return undefined;
    // Unchecked, no tile warns of its background; the next change of the renders asks again. An
    // answer to an earlier ask is dropped, so a burst of renders never lands an older list last.
    let isCurrent = true;
    api.generate.backgrounds().then((d) => { if (isCurrent) setBackgrounds(d.backgrounds); }).catch(() => {});
    return () => { isCurrent = false; };
  }, [renderKey]);
  return (item: Entry) => (isHere(item) && item.render_id ? backgrounds[item.render_id] : null);
}

// `onLanded` is called when a render in the open project's line ends after this place opened, so
// what it made shows without a reload (assets is often opened while they render: the edit
// toast's *see the edits…*). The renders that had ended before it opened are not news.
// Calls `onLanded` when a job of the line ends that had not ended before.
export function useRendersLanded(onLanded: () => void) {
  const { line } = useContext(JobContext);
  const ended = (line?.entries ?? []).filter((entry) => ENDED.includes(entry.state)).map((entry) => entry.id);
  const seenRef = useRef<Set<string> | null>(null);
  const key = ended.join(",");
  useEffect(() => {
    const seen = seenRef.current;
    seenRef.current = new Set(ended);
    if (seen && ended.some((id) => !seen.has(id))) onLanded();
  }, [key]);
}

// The layouts: by run, by prompt, by look and by sweep lay out what is loaded.
function useLaid(shown: Entry[], layout: Layout, beside: Beside, setEntries: (change: (now: Entry[]) => Entry[]) => void) {
  const looks = useLooks((moved) => setEntries((now) => merged(now, moved)));
  const [unfolded, setUnfolded] = useState<Set<number | null>>(() => new Set());
  const toggleEarlier = (index: number | null) => setUnfolded((set) => toggled(set, index));
  return { looks, unfolded, toggleEarlier, ...laidOut(shown, layout, looks.looks, unfolded, beside.landed) };
}

// How the rows are seen (desktop look canvas 2026-12-04): tiles or the details view's table
// (`assets.view`), the details pane folded or not (`assets.pane`), and a column the table sorts by
// apart from the server's sort (`byColumn`, null while the sort menu's own holds): the rows read
// so far, sorted here, so every layout and the viewer walk them in that order.
function useSeeing(shown: Entry[], names?: ColumnNames) {
  const [view, setView] = usePref<View>("assets.view", "tiles", { valid: isView, scope: "global" });
  const [isPaneOpen, togglePane] = useDetailsPane("assets.pane");
  const [byColumn, setByColumn] = useState<TableSort>(null);
  const sorted = useMemo(() => (byColumn ? sortedRows(shown, (item) => columnValue(item, byColumn.column, names), byColumn.direction) : shown),
    [shown, byColumn]);
  return { view, setView, isPaneOpen, togglePane, byColumn, setByColumn, sorted };
}

// `folder` is the open project's (its renders are the ones build, compare and edit take); `onChanged`
// hears that the counts moved (the rail's badge).
export function useAssetsList(folder: string | null | undefined, onChanged?: (() => void) | null, names?: ColumnNames) {
  const showBanner = useBanner();
  const fail = (e: unknown) => showBanner.error(e as ToastWhat); // what is thrown here: an Error, or a sentence
  const address = useAddress();
  const [layout, setLayout] = usePref<Layout>("assets.layout", "run", { valid: isLayout });
  const [tiles, setTiles] = useTileSize("assets", "global");
  // What a tile says here (show…, or settings › gallery's defaults).
  const parts = useShown("tiles", "assets").on;
  const [revision, setRevision] = useState(0);
  const changed = () => { setRevision((n) => n + 1); if (onChanged) onChanged(); };
  const query = useAssetsQuery(address, revision, fail);
  const { pages } = query;
  // The counts and the rows read again: something came in, went, or changed on the server.
  const refresh = () => { changed(); pages.reload(); };
  useRendersLanded(refresh);
  const all = pages.entries || [];
  const mark = (ids: string[], change: MarkChange) => api.assets.mark(ids, change).then((r) => { changed(); return r; });
  const marked = useMarked(all, pages.setEntries, mark, showBanner, useState(NO_FILTER));
  const isHere = hereIn(folder);
  const busyOf = useBackgrounds(all, isHere);
  const seeing = useSeeing(marked.shown, names);
  const beside = useBeside();
  const laid = useLaid(seeing.sorted, layout, beside, pages.setEntries);
  return { showBanner, fail, address, layout, setLayout, tiles, setTiles, parts, revision, changed, refresh, ...query, all, marked, isHere, busyOf, laid, seeing, coming: beside.coming };
}

export type AssetsList = ReturnType<typeof useAssetsList>;
