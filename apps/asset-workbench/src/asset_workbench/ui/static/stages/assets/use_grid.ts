// The assets' grid: the keyboard cursor and its keys (the "assets" scope), the batches it reads
// on, and a click's selection (shift-click selects a range). The details view's table is walked
// the same way (its rows carry `data-at` as the tiles do), so one cursor and one selection serve
// both views; `i` folds the details pane, ctrl+1 and ctrl+2 switch the view.

import type { RefObject } from "preact";
import { useRef } from "../../vendor/hooks.module.js";
import { useNearEnd } from "../../lib/hooks.js";
import { useRangePick } from "../../lib/range_pick.js";
import { useGridCursor } from "../../lib/gridcursor.js";
import { useKeymap } from "../../lib/keymap.js";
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

// The keys' actions on the tile under the cursor (or the selection, for remove).
function gridKeys(list: AssetsList, viewer: Viewer, states: States, selectedNow: { current: Entry[] }) {
  const { ordered } = list.laid;
  const { marked } = list;
  const under = (i: Index) => (i === null ? null : ordered[i]);
  const onItem = (act: (item: Entry) => unknown) => (_event: KeyboardEvent, i: Index) => {
    const item = under(i);
    if (!item) return false;
    act(item);
  };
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
      states.toggleKeep(item);
    },
    drop: onItem(states.toggleDrop),
    star: onItem((item) => marked.apply([item.id], { starred: !item.starred })),
    select: onItem((item) => marked.toggleSelected(item.id)),
    play: onItem((item) => toggleTrack(item.id)),
    pane: (event: KeyboardEvent) => { event.preventDefault(); list.seeing.togglePane(); },
    details: (event: KeyboardEvent, i: Index) => { if (!under(i) || isOnButton(event)) return false; viewer.setOpen(i); },
  };
}

export function useAssetsGrid(list: AssetsList, viewer: Viewer, states: States, handoffs: Handoffs) {
  const { pages, all, marked } = list;
  const { ordered } = list.laid;
  const sentinelRef = useRef<HTMLDivElement | null>(null);
  useNearEnd(sentinelRef, pages.more, pages.hasMore);
  const batches = { limit: ordered.length, held: pages.hasMore ? pages.total - all.length : 0, more: pages.more, sentinelRef };
  const selectedNow = useRef<Entry[]>([]);
  selectedNow.current = marked.bulk.items;
  const { building, extracting, exporting, comparing, makingFor, assigning } = handoffs.is;
  const isDialogOpen = !!(viewer.open !== null || building || extracting || exporting || comparing
    || states.removing || makingFor || assigning);
  const { cursor, setCursor, gridRef } = useGridCursor({
    count: ordered.length, active: !isDialogOpen, batches, onEscape: marked.bulk.onClear, scope: "assets",
    on: gridKeys(list, viewer, states, selectedNow),
  });
  // Tiles or the details view's table, with ctrl held (which the cursor leaves to the page).
  const view = (next: "tiles" | "details") => (event: KeyboardEvent) => { event.preventDefault(); list.seeing.setView(next); };
  useKeymap("assets", { tilesView: view("tiles"), detailsView: view("details") }, { active: !isDialogOpen });
  const pick = useRangePick((entry: Entry) => entry.id, {
    plain: "toggle",
    onRange: (range) => marked.selectMany(range.map((entry) => entry.id)),
    onToggle: (entry) => marked.toggleSelected(entry.id),
  });
  const clickTile = (event: MouseEvent, item: Entry, i: number) => {
    pick.click(item, event, ordered);
    setCursor(i);
  };
  // The grid's box is the div the place draws it in.
  return { cursor, gridRef: gridRef as RefObject<HTMLDivElement | null>, sentinelRef, clickTile };
}

export type AssetsGrid = ReturnType<typeof useAssetsGrid>;
