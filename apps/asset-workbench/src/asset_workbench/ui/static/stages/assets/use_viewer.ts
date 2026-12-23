// The picture opened in the assets (assets_viewer.tsx): which row it is and which of its views,
// held in the address (?item=, ?view=), followed when the address changes, and what it is shown
// as. One reached from its page that the list does not show (an edit that waits to review while
// what is kept is listed) is a guest: it stands after the one it was reached from.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { dropHashParam, setHashParams, useHashParam } from "../../lib/route.js";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import type { Entry } from "./assets_model.js";
import type { AssetsList } from "./use_assets_list.js";

export type ViewerItem = Entry & { src: string };
export type PictureView = "picture" | "colours";
type Guest = { entry: Entry; after: string };

// An address of before (view=sides, view=moves) opens on the picture: those are a character's now.
const isPictureView = (value: string | null): value is PictureView => value === "colours";

// The rows as they are walked: the list's, with the guest after the one it was reached from.
function withGuest(ordered: Entry[], guest: Guest | null): Entry[] {
  if (!guest || ordered.some((item) => item.id === guest.entry.id)) return ordered;
  const at = ordered.findIndex((item) => item.id === guest.after);
  return [...ordered.slice(0, at + 1), guest.entry, ...ordered.slice(at + 1)];
}

// A render held here is shown from its render (the clip player reads its frames there), unless
// it was changed in its place since (a quick turn replaced it): then the library's file, asked
// for by when it changed, so the browser's copy of the old one is not shown.
const srcFor = (item: Entry, isHere: boolean): string => (isHere && item.render_id && !item.edited ? api.generate.imageUrl(item.render_id)
  : api.library.imageUrl(item.id) + (item.edited ? `?v=${encodeURIComponent(item.edited)}` : ""));

export function useViewer({ laid, pages, isHere }: AssetsList) {
  const [guest, setGuest] = useState<Guest | null>(null);
  const ordered = withGuest(laid.ordered, guest);
  const [open, setOpenState] = useState<number | null>(null);
  const itemParam = useHashParam("item");
  const viewParam = useHashParam("view");
  const view: PictureView = isPictureView(viewParam) ? viewParam : "picture";
  // What lands beside a picture moves the rows: the address says which one is open, not its place.
  const addressed = itemParam === null ? -1 : ordered.findIndex((item) => item.id === itemParam);
  const at = addressed >= 0 ? addressed : Math.min(open ?? 0, ordered.length - 1);
  const setOpen = (index: number | null) => {
    if (index === null) {
      setGuest(null);
      if (dropHashParam("item")) return;
      setHashParams({ view: null });
      setOpenState(null);
      return;
    }
    setOpenState(index);
    if (index >= ordered.length - 2) pages.more();
    const id = ordered[Math.min(index, ordered.length - 1)]?.id;
    setHashParams({ item: id ?? null }, { push: open === null && id != null });
  };
  const openEntry = (entry: Entry) => {
    setGuest({ entry, after: ordered[at]?.id ?? "" });
    setHashParams({ item: entry.id });
  };
  // Opened from the list, a view is a step back away; on the page it takes the one shown's place.
  const openView = (entry: Entry, name: PictureView) =>
    setHashParams({ item: entry.id, view: name === "picture" ? null : name }, { push: open === null });
  // A guest is not in the rows a change is laid on, so it is told what it is now.
  const refresh = (entry: Entry) => setGuest((now) => (now && now.entry.id === entry.id ? { ...now, entry } : now));
  const orderKey = ordered.map((item) => item.id).join(",");
  useEffect(() => {
    if (itemParam === null) { setOpenState(null); setGuest(null); return; }
    if (addressed >= 0) setOpenState(addressed);
    else if (pages.hasMore) pages.more();
  }, [itemParam, orderKey]);
  const srcOf = (item: Entry) => srcFor(item, isHere(item));
  const items: ViewerItem[] = open === null ? [] : ordered.map((item) => ({ ...item, src: srcOf(item) }));
  return { open, setOpen, setOpenState, openEntry, openView, refresh, view, srcOf, items, at };
}

export type Viewer = ReturnType<typeof useViewer>;

// A render held here is its own history, kept or not (keeping it made no new item); what was
// kept from elsewhere, made here (a sheet) or changed in its place since, has the library's.
export function historyOf(item: Entry, isHere: boolean) {
  if (isHere && item.render_id && !item.edited) return { kind: "render", id: item.render_id };
  return { kind: "library", id: item.id, empty: item.origin ? undefined : t("Kept before history was recorded, so where it came from is not known.") };
}
