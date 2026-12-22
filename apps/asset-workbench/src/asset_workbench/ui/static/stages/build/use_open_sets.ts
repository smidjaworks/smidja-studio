// The frame sets open as tabs (open_tabs.ts) as the build page holds them: read again into what the
// game's sets are now on every state read, a tab opened on the mode it was left on (pick or
// edit), and a tab closed: the next one opens, and closing the last leaves no set open
// (`POST /build/frames/close`), so the place shows the sets open lately.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { workingWhile } from "../../ui/banner.js";
import type { Toaster } from "../../ui/banner.js";
import { t } from "../../lib/i18n.js";
import { closed, isMode, isSame, neighbour, readOpenSets, reconciled, writeOpenSets } from "./open_tabs.js";
import type { Mode, OpenSets, Recent } from "./open_tabs.js";
import type { BuildState } from "./build_setbar.js";

type OpenSetsFrom = {
  state: BuildState | null; step: string; reread: () => void; showBanner: Toaster;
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

export function useOpenSets({ state, step, reread, showBanner, onStart }: OpenSetsFrom) {
  const { open, held, commit } = useHeldTabs();
  // The set a tab is opening: until the state says it is open, the step shown is not its mode yet.
  const opening = useRef<string | null>(null);
  useEffect(() => {
    if (!state || (!state.active && !held.current)) return;
    if (opening.current && state.active === opening.current) opening.current = null;
    commit(reconciled(held.current, new Set(state.sets.map((set) => set.name)), state.active, opening.current ? "" : step));
  }, [state, step]);
  const failed = (error: unknown) => showBanner.error(error as Error);
  const openSet = (name: string, mode?: Mode) => {
    opening.current = name;
    return workingWhile(showBanner, t("opening {name}…", { name }), api.build.open(name))
      .then(() => { reread(); if (mode && isMode(step) && mode !== step && onStart) onStart(mode); })
      .catch((error) => { opening.current = null; failed(error); });
  };
  const openTab = (name: string) => openSet(name, held.current?.sets.find((tab) => tab.name === name)?.mode);
  const closeTab = (name: string) => {
    const now = held.current;
    if (!now || !state) return;
    const at = now.sets.findIndex((tab) => tab.name === name);
    const isShown = name === state.active;
    commit(closed(now, name, { mode: now.sets[at]?.mode, ...(isShown ? aboutOpen(state) : {}) }));
    if (!isShown) return;
    const next = neighbour(now.sets, at);
    if (next) openSet(next.name, next.mode);
    else api.build.close().then(reread).catch(failed);
  };
  return { open, openSet, openTab, closeTab };
}

export type OpenSetTabs = ReturnType<typeof useOpenSets>;
