// A keyboard cursor over a grid of tiles (`.gallery-tile[data-at]`), shared by the gallery
// and the library: the arrows move it, Escape drops it, and every other key goes to the page,
// which acts on the tile under it. The page draws the cursor by passing `at` and `cursor` to
// ImageTile, and puts `gridRef` on an element holding the tiles.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import type { RefObject } from "../vendor/preact.module.js";
import { tileInRow } from "./gridnav.js";
import { useKeys } from "./keys.js";
import { actionOf, chordOf, type KeyAction } from "./keymap.js";
import { clamp } from "./format.js";
import { w } from "./i18n.js";

type CursorAt = number | null;
type CursorUpdate = CursorAt | ((at: CursorAt) => CursorAt);
// useProgressive's answer, as far as the cursor reads it.
type Batches = { limit: number; held: number; more: () => void };
type GridActionHandler = (event: KeyboardEvent, index: CursorAt) => boolean | void;

export type GridCursorOptions = {
  count: number;
  active?: boolean;
  batches?: Batches | null;
  onEscape?: (() => void) | null;
  onStep?: ((at: number, isExtending: boolean) => void) | null;
  scope?: string | null;
  on?: Record<string, GridActionHandler | undefined> | null;
  onKey?: ((event: KeyboardEvent, index: CursorAt) => void) | null;
};
export type GridCursor = {
  cursor: CursorAt;
  setCursor: (next: CursorUpdate) => void;
  gridRef: RefObject<HTMLElement | null>;
};

// A grid's keymap scope (lib/keymap.js): the cursor's own arrows and Escape, fixed, around the
// grid's actions. `gridActions({ keep: { keys: ["k"], label: "keep" } })`.
export const gridActions = (own: Record<string, KeyAction>): Record<string, KeyAction> => ({
  move: { keys: ["arrowleft", "arrowright", "arrowup", "arrowdown"], label: w("move"), fixed: true },
  ...own,
  clear: { keys: ["escape"], label: w("deselect"), fixed: true },
});

const SIDEWAYS: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1 };
const UPRIGHT: Record<string, number> = { ArrowUp: -1, ArrowDown: 1 };

// The cursor as state, for drawing, and as a ref, current the moment a key is handled: keys
// typed faster than a render (an arrow then k) still act on the tile the arrow moved to.
function useCursorState(): [CursorAt, (next: CursorUpdate) => void, { current: CursorAt }] {
  const [cursor, setCursorState] = useState<CursorAt>(null);
  const cursorAt = useRef<CursorAt>(null);
  const setCursor = (next: CursorUpdate): void => {
    cursorAt.current = typeof next === "function" ? next(cursorAt.current) : next;
    setCursorState(cursorAt.current);
  };
  return [cursor, setCursor, cursorAt];
}

// Up and down go to the tile drawn above or below, since a group starts its own row; past the
// last row drawn, the next batch is drawn.
function moveUpOrDown(grid: HTMLElement | null, cursorAt: CursorAt, direction: number,
  setCursor: (next: CursorUpdate) => void, batches: Batches | null | undefined): void {
  const from = cursorAt === null || !grid ? null : grid.querySelector(`[data-at="${cursorAt}"]`);
  if (!grid || !from) { setCursor(0); return; }
  const to = tileInRow(grid.querySelectorAll("[data-at]"), from, direction);
  if (to) setCursor(Number(to.dataset.at));
  else if (direction > 0 && batches && batches.held > 0) batches.more();
}

// A key that is neither an arrow nor Escape: the scope's action bound to it, else `onKey`.
function otherKey(event: KeyboardEvent, index: CursorAt, { scope, on, onKey }: GridCursorOptions): boolean {
  const id = scope && on ? actionOf(scope, chordOf(event)) : null;
  const handler = id && on ? on[id] : undefined;
  if (handler) return handler(event, index) !== false;
  if (onKey) onKey(event, index);
  return event.defaultPrevented;
}

// The cursor's keys: arrows move it, Escape drops it, the rest go to the page.
function useGridKeys(options: GridCursorOptions, gridRef: RefObject<HTMLElement | null>,
  cursorAt: { current: CursorAt }, setCursor: (next: CursorUpdate) => void): void {
  const { count, active = true, batches, onEscape, onStep } = options;
  const stepped = (event: KeyboardEvent) => { if (onStep && cursorAt.current !== null) onStep(cursorAt.current, event.shiftKey); };
  useKeys((event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return false;
    if (event.key === "Escape") {
      if (onEscape) onEscape();
      setCursor(null);
      return true;
    }
    if (count === 0) return false;
    const step = SIDEWAYS[event.key];
    if (step !== undefined) {
      event.preventDefault();
      setCursor((at) => (at === null ? 0 : clamp(at + step, 0, count - 1)));
      stepped(event);
      return true;
    }
    const direction = UPRIGHT[event.key];
    if (direction !== undefined) {
      event.preventDefault();
      moveUpOrDown(gridRef.current, cursorAt.current, direction, setCursor, batches);
      stepped(event);
      return true;
    }
    const at = cursorAt.current;
    return otherKey(event, at === null ? null : Math.min(at, count - 1), options);
  }, { active });
}

// `count`      how many tiles there are, in the order the arrows step through them
// `active`     false while a dialog or the viewer is open, so the keys are left alone
// `batches`    useProgressive's result, when the tiles are drawn a batch at a time
// `onEscape`   runs on Escape, after the cursor is dropped (clear the selection)
// `onStep`     runs after an arrow moved the cursor, with whether shift was held (it extends a selection)
// `scope`, `on`  the keymap scope and `on[id](event, index)` for its actions as bound now;
//              `index` is the cursor's tile, or null when it is not on one; false lets the key go on
// `onKey(event, index)`  a key bound to no action. The page calls preventDefault itself for the
//              keys it takes.
// Keys are ignored while typing in a field, and with ctrl, meta or alt held.
export function useGridCursor(options: GridCursorOptions): GridCursor {
  const { batches } = options;
  const [cursor, setCursor, cursorAt] = useCursorState();
  const gridRef = useRef<HTMLElement | null>(null);
  useGridKeys(options, gridRef, cursorAt, setCursor);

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
