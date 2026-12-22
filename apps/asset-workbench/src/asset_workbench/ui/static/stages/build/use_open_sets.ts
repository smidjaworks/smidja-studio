// The frame sets open as tabs (open_tabs.ts) as the build page holds them: read again into what the
// game's sets are now on every state read, a tab opened on the mode it was left on (pick or
// edit), and a tab closed: the next one opens, and closing the last leaves no set open
// (`POST /build/frames/close`), so the place shows the sets open lately.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { workingWhile } from "../../ui/banner.js";
import type { Toaster } from "../../ui/banner.js";
import { t } from "../../lib/i18n.js";
import { closed, isMode, isSame, nearestLeft, readOpenSets, reconciled, writeOpenSets } from "./open_tabs.js";
import type { Mode, OpenSets, Recent } from "./open_tabs.js";
import type { BuildState } from "./build_setbar.js";
import { afterUnmount, useTabMoves } from "./use_tab_moves.js";

type OpenSetsFrom = {
  state: BuildState | null; step: string; reread: () => void; leave: () => void; showBanner: Toaster;
  onStart?: ((step: string) => void) | null;
};

// The open set's version and its mark, for its row among the sets closed lately.
function aboutOpen(state: BuildState): Omit<Recent, "name" | "at"> {
  const held = state.versions;
  const now = held ? held.versions.find((each) => each.n === held.current) : undefined;
  return now ? { version: now.n, mark: now.mark } : {};
}

// The tabs, written to the game's preferences only when they change.
function useHeldTabs() {
  const [open, setOpen] = useState<OpenSets | null>(readOpenSets);
  const held = useRef<OpenSets | null>(open);
  const commit = (next: OpenSets) => {
    if (isSame(next, held.current)) return;
    held.current = next;
    setOpen(next);
    writeOpenSets(next);
  };
  return { open, held, commit };
}

export function useOpenSets({ state, step, reread, leave, showBanner, onStart }: OpenSetsFrom) {
  const { open, held, commit } = useHeldTabs();
  const moves = useTabMoves(state, reread, showBanner);
  useEffect(() => {
    if (!state || (!state.active && !held.current)) return;
    // On its way to another tab, the state still names the one before, and the step may be its mode.
    const [active, mode] = moves.isSettled() ? [state.active, step] : [null, ""];
    commit(reconciled(held.current, new Set(state.sets.map((set) => set.name)), active, mode));
  }, [state, step]);
  const openSet = async (name: string, mode?: Mode) => {
    const isOpen = await moves.go(name, () => workingWhile(showBanner, t("opening {name}…", { name }), api.build.open(name)));
    if (isOpen && mode && isMode(step) && mode !== step && onStart) onStart(mode);
  };
  const openTab = (name: string) => openSet(name, held.current?.sets.find((tab) => tab.name === name)?.mode);
  // Several tabs closed as one step: when the open one is among them, the nearest left opens.
  const closeTabs = (names: ReadonlyArray<string>) => {
    const now = held.current;
    if (!now || !state) return;
    const shown = moves.target(state.active);
    commit(names.reduce((left, name) => {
      const mode = left.sets.find((tab) => tab.name === name)?.mode;
      return closed(left, name, { mode, ...(name === state.active ? aboutOpen(state) : {}) });
    }, now));
    if (shown === null || !names.includes(shown)) return;
    const next = nearestLeft(now.sets, (tab) => tab.name === shown, (tab) => names.includes(tab.name));
    if (next) openSet(next.name, next.mode);
    else closeLast();
  };
  // The last tab: the step page goes first, so nothing on it asks of a set no longer open; the
  // close waits a turn for it to unmount (edit's hand work then waits on the change, as it does
  // for another set).
  const closeLast = () => {
    leave();
    moves.go(null, () => afterUnmount().then(api.build.close));
  };
  return { open, openSet, openTab, closeTabs };
}

export type OpenSetTabs = ReturnType<typeof useOpenSets>;
