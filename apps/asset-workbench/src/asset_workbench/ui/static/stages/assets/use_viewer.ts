// The assets' viewer (the lightbox): which row is open, held in the address (?item=), followed
// when the address changes, and what it is shown as.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { dropHashParam, setHashParams, useHashParam } from "../../lib/route.js";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import type { Entry } from "./assets_model.js";
import type { AssetsList } from "./use_assets_list.js";

export type ViewerItem = Entry & { src: string };

export function useViewer({ laid, pages, isHere }: AssetsList) {
  const { ordered } = laid;
  const [open, setOpenState] = useState<number | null>(null);
  const itemParam = useHashParam("item");
  const setOpen = (index: number | null) => {
    if (index === null && dropHashParam("item")) return;
    setOpenState(index);
    if (index === null) return;
    if (index >= ordered.length - 2) pages.more();
    const id = ordered[Math.min(index, ordered.length - 1)]?.id;
    setHashParams({ item: id ?? null }, { push: open === null && id != null });
  };
  const orderKey = ordered.map((item) => item.id).join(",");
  const openId = open === null ? null : ordered[Math.min(open, ordered.length - 1)]?.id ?? null;
  useEffect(() => {
    if (itemParam === openId) return;
    if (itemParam === null) { setOpenState(null); return; }
    const index = ordered.findIndex((item) => item.id === itemParam);
    if (index >= 0) setOpenState(index);
    else if (pages.hasMore) pages.more();
  }, [itemParam, orderKey]);
  // A render held here is shown from its render (the clip player reads its frames there), unless
  // it was changed in its place since (a quick turn replaced it): then the library's file, asked
  // for by when it changed, so the browser's copy of the old one is not shown.
  const srcOf = (item: Entry) => (isHere(item) && item.render_id && !item.edited ? api.generate.imageUrl(item.render_id)
    : api.library.imageUrl(item.id) + (item.edited ? `?v=${encodeURIComponent(item.edited)}` : ""));
  const items: ViewerItem[] = open === null ? [] : ordered.map((item) => ({ ...item, src: srcOf(item) }));
  const at = Math.min(open ?? 0, items.length - 1);
  return { open, setOpen, setOpenState, srcOf, items, at };
}

export type Viewer = ReturnType<typeof useViewer>;

// A render held here is its own history, kept or not (keeping it made no new item); what was
// kept from elsewhere, made here (a sheet) or changed in its place since, has the library's.
export function historyOf(item: Entry, isHere: boolean) {
  if (isHere && item.render_id && !item.edited) return { kind: "render", id: item.render_id };
  return { kind: "library", id: item.id, empty: item.origin ? undefined : t("Kept before history was recorded, so where it came from is not known.") };
}
