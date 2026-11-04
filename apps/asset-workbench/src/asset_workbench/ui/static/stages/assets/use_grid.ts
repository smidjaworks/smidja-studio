// The assets' grid: the keyboard cursor and its keys (the "assets" scope), the batches it reads
// on, and a click's selection (shift-click selects a range).

import type { RefObject } from "preact";
import { useRef } from "../../vendor/hooks.module.js";
import { useNearEnd } from "../../lib/hooks.js";
import { useGridCursor } from "../../lib/gridcursor.js";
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
  const isDialogOpen = !!(viewer.open !== null || handoffs.building || handoffs.extracting || handoffs.exporting || handoffs.comparing
    || states.removing || handoffs.makingFor || handoffs.editing || handoffs.rotating || handoffs.moving || handoffs.assigning);
  const { cursor, setCursor, gridRef } = useGridCursor({
    count: ordered.length, active: !isDialogOpen, batches, onEscape: marked.bulk.onClear, scope: "assets",
    on: gridKeys(list, viewer, states, selectedNow),
  });
  const lastClicked = useRef<string | null>(null);
  const clickTile = (event: MouseEvent, item: Entry, i: number) => {
    const from = lastClicked.current === null ? -1 : ordered.findIndex((x) => x.id === lastClicked.current);
    if (event.shiftKey && from >= 0) {
      const [lo, hi] = from < i ? [from, i] : [i, from];
      marked.selectMany(ordered.slice(lo, hi + 1).map((x) => x.id));
    } else marked.toggleSelected(item.id);
    lastClicked.current = item.id;
    setCursor(i);
  };
  // The grid's box is the div the place draws it in.
  return { cursor, gridRef: gridRef as RefObject<HTMLDivElement | null>, sentinelRef, clickTile };
}

export type AssetsGrid = ReturnType<typeof useAssetsGrid>;
