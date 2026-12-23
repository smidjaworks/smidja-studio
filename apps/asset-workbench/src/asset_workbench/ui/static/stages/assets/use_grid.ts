// The assets' grid: the keyboard cursor and its keys (the "assets" scope), the batches it reads
// on, a click's selection, which is a file explorer's (a click picks one, ctrl adds or takes one,
// shift picks up to here, ctrl+A all, the space between the tiles none), and where a right-click
// opened the menu (asset_menu.tsx). The details view's table is walked
// the same way (its rows carry `data-at` as the tiles do), so one cursor and one selection serve
// both views; `i` folds the details pane, ctrl+1 and ctrl+2 switch the view.

import type { RefObject } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { useNearEnd } from "../../lib/hooks.js";
import { useRangePick } from "../../lib/range_pick.js";
import { useGridCursor } from "../../lib/gridcursor.js";
import { useKeymap } from "../../lib/keymap.js";
import type { Point } from "../../lib/pointer.js";
import { toggleTrack } from "../../shared/track_player.js";
import { tileSizeActions } from "../../shared/tilesize.js";
import type { Entry } from "./assets_model.js";
import type { AssetsList } from "./use_assets_list.js";
import type { Viewer } from "./use_viewer.js";
import type { States } from "./use_states.js";
import type { Handoffs } from "./use_handoffs.js";

type Index = number | null;

const isOnButton = (event: KeyboardEvent): boolean => {
  const target = event.target as Element | null; // a key's target is an element of the page
  return !!target && /^(BUTTON|A)$/.test(target.tagName);
};

// Between the tiles: the list, a grid or a group, not anything in one.
const BETWEEN = ".assets-list, .gallery-grid, .prompt-group";

// A click's selection and the arrows', and the menu a right-click opens on it: on one not
// selected it picks that one first, on one that is it acts on them all.
function useTilePicks(list: AssetsList) {
  const { marked } = list;
  const { ordered } = list.laid;
  const [menuAt, setMenuAt] = useState<Point | null>(null);
  // A tile a click picked alone goes along with the arrows, as in a file explorer; what ctrl, shift
  // or `x` put together stays while the cursor walks on.
  const isFollowing = useRef(false);
  const pickOne = (entry: Entry) => { marked.selectOnly([entry.id]); isFollowing.current = true; };
  const pick = useRangePick((entry: Entry) => entry.id, {
    plain: "only",
    onRange: (range, isAdding) => {
      isFollowing.current = false;
      (isAdding ? marked.selectMany : marked.selectOnly)(range.map((entry) => entry.id));
    },
    onToggle: (entry) => { isFollowing.current = false; marked.toggleSelected(entry.id); },
    onOnly: pickOne,
  });
  // Shift and an arrow select on to the cursor; an arrow alone moves it, and the next range starts there.
  const step = (at: number, isExtending: boolean) => {
    const entry = ordered[at];
    if (!entry) return;
    if (isExtending) { pick.extend(entry, ordered); return; }
    pick.start(entry);
    if (isFollowing.current && marked.selected.size === 1) pickOne(entry);
  };
  const menuOn = (entry: Entry, at: Point) => {
    if (!marked.selected.has(entry.id)) { pickOne(entry); pick.start(entry); }
    setMenuAt(at);
  };
  const toggle = (entry: Entry) => { isFollowing.current = false; pick.start(entry); marked.toggleSelected(entry.id); };
  return { pick, step, toggle, menuAt, menuOn, closeMenu: () => setMenuAt(null) };
}

type TilePicks = ReturnType<typeof useTilePicks>;

// The menu's key on the tile under the cursor: over the tile, not where the pointer happens to be.
function menuByKey(event: KeyboardEvent, i: Index, list: AssetsList, picks: TilePicks, grid: HTMLElement | null): boolean {
  const entry = i === null ? null : list.laid.ordered[i];
  const tile = grid?.querySelector(`[data-at="${i}"]`);
  if (!entry || !tile || (event.key === "F10" && !event.shiftKey)) return false;
  event.preventDefault();
  const box = tile.getBoundingClientRect();
  picks.menuOn(entry, { x: box.left + 24, y: box.top + 24 });
  return true;
}

// The keys' actions on the tile under the cursor, or on everything selected when it is one of them
// (for remove, whenever something is).
function gridKeys(list: AssetsList, viewer: Viewer, states: States, handoffs: Handoffs, selectedNow: { current: Entry[] }, picks: TilePicks) {
  const { ordered } = list.laid;
  const { marked } = list;
  const under = (i: Index) => (i === null ? null : ordered[i]);
  const onItem = (act: (item: Entry) => unknown) => (_event: KeyboardEvent, i: Index) => {
    const item = under(i);
    if (!item) return false;
    act(item);
  };
  const targets = (item: Entry): Entry[] => (selectedNow.current.some((one) => one.id === item.id) ? selectedNow.current : [item]);
  return {
    ...tileSizeActions(list.tiles, list.setTiles),
    remove: (event: KeyboardEvent, i: Index) => {
      const chosen = selectedNow.current.length ? selectedNow.current : i === null ? [] : [ordered[i]];
      if (!chosen.length) return false;
      event.preventDefault();
      states.setRemoving(chosen);
    },
    keep: (event: KeyboardEvent, i: Index) => {
      const item = under(i);
      if (!item || (event.key === " " && isOnButton(event))) return false;
      event.preventDefault();
      states.toggleState(targets(item), "kept");
    },
    drop: onItem((item) => states.toggleState(targets(item), "dropped")),
    star: onItem((item) => states.toggleStar(targets(item))),
    again: onItem((item) => { const { why, open } = handoffs.againOf(item); if (why) list.showBanner(why); else open(); }),
    select: onItem(picks.toggle),
    play: onItem((item) => toggleTrack(item.id)),
    pane: (event: KeyboardEvent) => { event.preventDefault(); list.seeing.togglePane(); },
    details: (event: KeyboardEvent, i: Index) => { if (!under(i) || isOnButton(event)) return false; viewer.setOpen(i); },
  };
}

// The cursor stays on its asset when a column's sort moves the rows under it: it is a place in the
// list, so without this the pane and the keys would take another asset. Rows that move as the
// next page loads (by run regroups them) keep the place, which the arrow keys walk on from.
function useCursorKeepsItsAsset(ordered: Entry[], cursor: number | null, setCursor: (at: number) => void, sort: string): void {
  const seen = useRef<{ sort: string; id: string | null }>({ sort, id: null });
  useEffect(() => {
    const before = seen.current;
    const now = before.sort !== sort && before.id !== null ? ordered.findIndex((entry) => entry.id === before.id) : -1;
    const at = now >= 0 ? now : cursor;
    seen.current = { sort, id: at !== null ? ordered[at]?.id ?? null : null };
    if (now >= 0 && now !== cursor) setCursor(now);
  }, [sort, cursor, ordered]);
}

export function useAssetsGrid(list: AssetsList, viewer: Viewer, states: States, handoffs: Handoffs) {
  const { pages, all, marked } = list;
  const { ordered } = list.laid;
  const sentinelRef = useRef<HTMLDivElement | null>(null);
  useNearEnd(sentinelRef, pages.more, pages.hasMore);
  const batches = { limit: ordered.length, held: pages.hasMore ? pages.total - all.length : 0, more: pages.more, sentinelRef };
  const selectedNow = useRef<Entry[]>([]);
  selectedNow.current = marked.bulk.items;
  const { building, extracting, contactFor, folderFor, comparing, makingFor, assigning } = handoffs.is;
  const isDialogOpen = !!(viewer.open !== null || building || extracting || contactFor || folderFor || comparing
    || states.removing || makingFor || assigning);
  const picks = useTilePicks(list);
  const { cursor, setCursor, gridRef } = useGridCursor({
    count: ordered.length, active: !isDialogOpen, batches, onEscape: marked.bulk.onClear, scope: "assets",
    onStep: picks.step,
    on: { ...gridKeys(list, viewer, states, handoffs, selectedNow, picks), menu: (event, i) => menuByKey(event, i, list, picks, gridRef.current) },
  });
  const sort = list.seeing.byColumn ? `${list.seeing.byColumn.column} ${list.seeing.byColumn.direction}` : "";
  useCursorKeepsItsAsset(ordered, cursor, setCursor, sort);
  // Tiles or the details view's table, with ctrl held (which the cursor leaves to the page).
  const view = (next: "tiles" | "details") => (event: KeyboardEvent) => { event.preventDefault(); list.seeing.setView(next); };
  const selectAll = (event: KeyboardEvent) => { event.preventDefault(); marked.selectOnly(ordered.map((entry) => entry.id)); };
  useKeymap("assets", { tilesView: view("tiles"), detailsView: view("details"), selectAll }, { active: !isDialogOpen });
  const clickTile = (event: MouseEvent, item: Entry, i: number) => {
    picks.pick.click(item, event, ordered);
    setCursor(i);
  };
  const openMenu = (event: MouseEvent, item: Entry, i: number) => {
    event.preventDefault();
    setCursor(i);
    picks.menuOn(item, { x: event.clientX, y: event.clientY });
  };
  const clickAway = (event: MouseEvent) => { if ((event.target as Element).matches(BETWEEN)) marked.bulk.onClear(); };
  // The grid's box is the div the place draws it in.
  return { cursor, gridRef: gridRef as RefObject<HTMLDivElement | null>, sentinelRef, clickTile, toggleTile: picks.toggle, clickAway, openMenu,
    menuAt: picks.menuAt, closeMenu: picks.closeMenu };
}

export type AssetsGrid = ReturnType<typeof useAssetsGrid>;
