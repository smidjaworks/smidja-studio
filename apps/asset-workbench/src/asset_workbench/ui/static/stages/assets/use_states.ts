// Keep, drop, back to review, and removed for good: what the assets place does to the rows' state.

import { useState } from "../../vendor/hooks.module.js";
import { setHashParams } from "../../lib/route.js";
import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { assetWhat } from "../../shared/asset_tile.js";
import { countText } from "../../shared/assets_search.js";
import { useProgress } from "../../state/progress.js";
import type { Entry, NextState } from "./assets_model.js";
import type { AssetsList } from "./use_assets_list.js";
import type { Viewer } from "./use_viewer.js";

type StateChange = Answer<"setAssetState"> & { cancelled?: boolean };

// What a remove says it removes: renders (their files go), or assets (only forgotten).
export const removeWhat = (chosen: Entry[]): string => (chosen.every((item) => item.render_id && item.state !== "kept")
  ? (chosen.length === 1 ? t("this render") : tn(chosen.length, "{n} renders", "{n} renders"))
  : chosen.length === 1 ? assetWhat(chosen[0]) : countText(chosen.length));

// The rows set to a state. `quiet` says nothing on the way (the review stage keeps its own count).
function useSetState({ showBanner, fail, pages, changed }: AssetsList) {
  const track = useProgress();
  return (chosen: Entry[], next: NextState, { quiet = false }: { quiet?: boolean } = {}): Promise<boolean> => {
    const ids = chosen.map((item) => item.id);
    if (!ids.length) return Promise.resolve(false);
    const call: Promise<StateChange> = next === "kept" && ids.length > 1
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
}

// Removed for good: a render's file goes; a kept file is only forgotten. The viewer moves on to
// the one that took the removed one's place.
function useRemove(list: AssetsList, viewer: Viewer) {
  const { showBanner, fail, pages, changed, marked, laid } = list;
  const [removing, setRemoving] = useState<Entry[] | null>(null);
  const remove = (chosen: Entry[]) => {
    const ids = chosen.map((item) => item.id);
    return api.assets.remove(ids).then((r) => {
      marked.deselect(ids);
      pages.setEntries((now) => now.filter((item) => !ids.includes(item.id)));
      const rest = laid.ordered.filter((item) => !ids.includes(item.id));
      if (viewer.open !== null && !rest.length) viewer.setOpen(null);
      else if (viewer.open !== null) {
        const next = Math.min(viewer.open, rest.length - 1);
        viewer.setOpenState(next);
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
  return { removing, setRemoving, remove };
}

export function useStates(list: AssetsList, viewer: Viewer) {
  const setStateOf = useSetState(list);
  const toggleKeep = (item: Entry) => setStateOf([item], item.state === "kept" ? "to_review" : "kept");
  const toggleDrop = (item: Entry) => setStateOf([item], item.state === "dropped" ? "to_review" : "dropped");
  const keepAll = (items: Entry[]) => setStateOf(items.filter((i) => i.state !== "kept"), "kept");
  return { setStateOf, toggleKeep, toggleDrop, keepAll, ...useRemove(list, viewer) };
}

export type States = ReturnType<typeof useStates>;
