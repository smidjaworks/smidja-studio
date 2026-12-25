// Keep, drop, back to review, and removed for good: what the assets place does to the rows' state.

import { useState } from "../../vendor/hooks.module.js";
import { setHashParams } from "../../lib/route.js";
import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { assetWhat } from "../../shared/asset_tile.js";
import { countText } from "../../shared/assets_search.js";
import { useProgress } from "../../state/progress.js";
import { groupKeyOf } from "./assets_model.js";
import type { Entry, NextState, StateId } from "./assets_model.js";
import type { AssetsList } from "./use_assets_list.js";
import type { Viewer } from "./use_viewer.js";

type StateChange = Answer<"setAssetState"> & { cancelled?: boolean };

// What a remove says it removes: renders (their files go), or assets (only forgotten).
export const removeWhat = (chosen: Entry[]): string => (chosen.every((item) => item.render_id && item.state !== "kept")
  ? (chosen.length === 1 ? t("this render") : tn(chosen.length, "{n} renders", "{n} renders"))
  : chosen.length === 1 ? assetWhat(chosen[0]) : countText(chosen.length));

// Whether a row in `state` still fits the state the place shows (all fits every state).
const fits = (shown: StateId | null, state: string): boolean => shown === null || shown === "all" || shown === state;

// Rows that left what is shown (removed, or kept under to review): they go from the loaded page and
// the selection, and an open viewer moves on to the one that took the first one's place.
function useLeave({ pages, marked, laid }: AssetsList, viewer: Viewer) {
  return (ids: string[]) => {
    if (!ids.length) return;
    const gone = new Set(ids);
    marked.deselect(ids);
    pages.forget(ids);
    if (viewer.open === null) return;
    const rest = laid.ordered.filter((item) => !gone.has(item.id));
    if (!rest.length) { viewer.setOpen(null); return; }
    const next = Math.min(viewer.open, rest.length - 1);
    viewer.setOpenState(next);
    setHashParams({ item: rest[next].id });
  };
}

// The rows set to a state. Those that no longer fit the state shown leave the grid where they
// stand, with nothing read again, so the scroll stays. `quiet` says nothing on the way (the review
// stage keeps its own count).
// `keptGroups` holds the groups (groupKeyOf) some of whose rows were kept and left the grid, so an
// edit's band still offers *drop the rest* for what waits beside them.
function useSetState(list: AssetsList, viewer: Viewer) {
  const { showBanner, fail, pages, changed, address } = list;
  const track = useProgress();
  const leave = useLeave(list, viewer);
  const [keptGroups, setKeptGroups] = useState<ReadonlySet<string>>(() => new Set());
  const leaveKept = (chosen: Entry[], moved: Set<string>) => {
    const keys = chosen.filter((item) => moved.has(item.id)).map(groupKeyOf);
    setKeptGroups((now) => new Set([...now, ...keys]));
  };
  const setStateOf = (chosen: Entry[], next: NextState, { quiet = false }: { quiet?: boolean } = {}): Promise<boolean> => {
    const ids = chosen.map((item) => item.id);
    if (!ids.length) return Promise.resolve(false);
    const call: Promise<StateChange> = next === "kept" && ids.length > 1
      ? track(t("keeping"), (id) => api.assets.state(ids, next, id), { stage: "keep" })
      : api.assets.state(ids, next);
    return call.then((r) => {
      if (r && r.cancelled) return false;
      const moved = new Set(r.changed);
      pages.setEntries((now) => now.map((item) => (moved.has(item.id) ? { ...item, state: next } : item)));
      if (!fits(address.state, next)) {
        if (next === "kept") leaveKept(chosen, moved);
        leave([...moved]);
      }
      const notes = (r.notes || []).join("; ");
      const failed = r.failed.length > 0;
      if (quiet) { if (notes) (failed ? showBanner.error : showBanner)(notes); }
      else if (next === "kept") (failed ? showBanner.error : showBanner.done)(tn(moved.size, "kept {n}", "kept {n}") + (notes ? ` · ${notes}` : ""));
      else if (next === "dropped") showBanner(tn(moved.size, "dropped {n}", "dropped {n}"));
      else showBanner(tn(moved.size, "{n} back to review", "{n} back to review"));
      if (!quiet) changed();
      return true;
    }).catch((e) => { fail(e); return false; });
  };
  return { setStateOf, keptGroups };
}

// Removed for good: a render's file goes; a kept file is only forgotten. The viewer moves on to
// the one that took the removed one's place.
function useRemove(list: AssetsList, viewer: Viewer) {
  const { showBanner, fail, refresh } = list;
  const leave = useLeave(list, viewer);
  const [removing, setRemoving] = useState<Entry[] | null>(null);
  const remove = (chosen: Entry[]) => {
    const ids = chosen.map((item) => item.id);
    return api.assets.remove(ids).then((r) => {
      leave(ids);
      const stuck = r.left || [];
      (stuck.length ? showBanner.error : showBanner.done)(tn(r.removed.length, "removed {n} for good", "removed {n} for good") +
        (stuck.length ? " · " + t("could not delete {files}", { files: stuck.join(", ") }) : ""));
      refresh();
      return true;
    }).catch((e) => { fail(e); return false; });
  };
  return { removing, setRemoving, remove };
}

export function useStates(list: AssetsList, viewer: Viewer) {
  const { setStateOf, keptGroups } = useSetState(list, viewer);
  // All set to `state`, or back to review when all are in it already; the star the same way.
  const toggleState = (chosen: Entry[], state: "kept" | "dropped") =>
    setStateOf(chosen, chosen.every((item) => item.state === state) ? "to_review" : state);
  const toggleStar = (chosen: Entry[]) =>
    list.marked.apply(chosen.map((item) => item.id), { starred: !chosen.every((item) => item.starred) });
  const toggleKeep = (item: Entry) => toggleState([item], "kept");
  const toggleDrop = (item: Entry) => toggleState([item], "dropped");
  const keepAll = (items: Entry[]) => setStateOf(items.filter((i) => i.state !== "kept"), "kept");
  return { setStateOf, keptGroups, toggleState, toggleStar, toggleKeep, toggleDrop, keepAll, ...useRemove(list, viewer) };
}

export type States = ReturnType<typeof useStates>;
