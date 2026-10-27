"use strict";

// A keyboard cursor over a grid of tiles (`.gallery-tile[data-at]`), shared by the gallery
// and the library: the arrows move it, Escape drops it, and every other key goes to the page,
// which acts on the tile under it. The page draws the cursor by passing `at` and `cursor` to
// ImageTile, and puts `gridRef` on an element holding the tiles.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { tileInRow } from "./gridnav.js";
import { useKeys } from "./keys.js";
import { actionOf, chordOf } from "./keymap.js";
import { clamp } from "./format.js";

// A grid's keymap scope (lib/keymap.js): the cursor's own arrows and Escape, fixed, around the
// grid's actions. `gridActions({ keep: { keys: ["k"], label: "keep" } })`.
export const gridActions = (own) => ({
  move: { keys: ["arrowleft", "arrowright", "arrowup", "arrowdown"], label: "move", fixed: true },
  ...own,
  clear: { keys: ["escape"], label: "clear selection", fixed: true },
});

// `count`      how many tiles there are, in the order the arrows step through them
// `active`     false while a dialog or the viewer is open, so the keys are left alone
// `batches`    useProgressive's result, when the tiles are drawn a batch at a time
// `onEscape`   runs on Escape, after the cursor is dropped (clear the selection)
// `scope`, `on`  the keymap scope and `on[id](event, index)` for its actions as bound now;
//              `index` is the cursor's tile, or null when it is not on one; false lets the key go on
// `onKey(event, index)`  a key bound to no action. The page calls preventDefault itself for the
//              keys it takes.
// Keys are ignored while typing in a field, and with ctrl, meta or alt held.
export function useGridCursor({ count, active = true, batches, onEscape, scope = null, on = null, onKey = null }) {
  const [cursor, setCursorState] = useState(null);
  // The ref is current the moment a key is handled, so keys typed faster than a
  // render (an arrow then k) still act on the tile the arrow moved to.
  const cursorAt = useRef(null);
  const setCursor = (next) => {
    cursorAt.current = typeof next === "function" ? next(cursorAt.current) : next;
    setCursorState(cursorAt.current);
  };
  const gridRef = useRef(null);

  useKeys((event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return false;
    if (event.key === "Escape") {
      if (onEscape) onEscape();
      setCursor(null);
      return true;
    }
    if (count === 0) return false;
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (step !== undefined) {
      event.preventDefault();
      setCursor((at) => (at === null ? 0 : clamp(at + step, 0, count - 1)));
      return true;
    }
    // Up and down go to the tile drawn above or below, since a group starts its own row.
    const dir = { ArrowUp: -1, ArrowDown: 1 }[event.key];
    if (dir !== undefined) {
      event.preventDefault();
      const grid = gridRef.current;
      const from = cursorAt.current === null || !grid ? null : grid.querySelector(`[data-at="${cursorAt.current}"]`);
      if (!from) { setCursor(0); return true; }
      const to = tileInRow(grid.querySelectorAll("[data-at]"), from, dir);
      if (to) setCursor(Number(to.dataset.at));
      else if (dir > 0 && batches && batches.held > 0) batches.more(); // past the last row drawn: draw the next batch
      return true;
    }
    const at = cursorAt.current;
    const index = at === null ? null : Math.min(at, count - 1);
    const id = scope && on ? actionOf(scope, chordOf(event)) : null;
    if (id && on[id]) return on[id](event, index) !== false;
    if (onKey) onKey(event, index);
    return event.defaultPrevented;
  }, { active });

  // A cursor moved past the tiles drawn (right along the last row) draws the next batch.
  useEffect(() => {
    if (batches && cursor !== null && cursor >= batches.limit) batches.more();
  }, [cursor, batches && batches.limit]);

  // Keep the cursor tile in view as it moves.
  useEffect(() => {
    if (cursor === null || !gridRef.current) return;
    const tile = gridRef.current.querySelector(`[data-at="${cursor}"]`);
    if (tile && tile.scrollIntoView) tile.scrollIntoView({ block: "nearest" });
  }, [cursor]);

  return { cursor, setCursor, gridRef };
}
