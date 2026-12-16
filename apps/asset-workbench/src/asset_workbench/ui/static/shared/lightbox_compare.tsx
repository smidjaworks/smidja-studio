// The viewer's before / after (canvas Fn4GGNfo, S1): a still made from another picture (an edit,
// a variant, a change of view, a turn kept as new) shows "show: this · before / after · side by
// side" on the stage's strip, and against its source as chosen (ui/before_after.tsx). The source
// is what its history says it was made from: the first picture among its parents, a frame set
// and a "more like" left out. With none the switch is not shown. The choice is a pref, so the
// next picture opens the same way; c turns before / after on and off.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { t } from "../lib/i18n.js";
import { usePref } from "../lib/prefs.js";
import { useAnswer } from "../lib/hooks.js";
import * as api from "../lib/api.js";
import { Segmented } from "../ui/toggles.js";
import { BeforeAfter } from "../ui/before_after.js";
import { sourceOf } from "./sources.js";
import type { HistoryLink, HistoryNode } from "./history_model.js";

// What the switch chooses; `source` is the source alone, while space is held on a picture's page.
export type CompareShow = "this" | "split" | "side";
export type CompareShown = CompareShow | "source";
// The item asked about: what the viewer's historyOf names.
export type CompareTarget = { kind: string; id: string; project?: string | null };

const SHOWS: ReadonlyArray<CompareShow> = ["this", "split", "side"];

const isPictureLink = (link: HistoryLink): boolean =>
  link.role !== "more like" && link.node.kind !== "frameset" && sourceOf(link.node).media(link.node) === "image";

// Where the picture an item was made from is shown from: held here, its own address; else its
// file, while there is one.
export function madeFromSrc(item: HistoryNode | null | undefined): string | null {
  const node = (item?.parents || []).find(isPictureLink)?.node;
  if (!node || node.state === "gone") return null;
  if (node.state === "held" && (node.here || node.kind === "library")) return sourceOf(node).imageUrl(node);
  return api.lineage.fileUrl(node.kind, node.id, node.project);
}

// The source's address for `target` (a still), once its history is read; null without one.
function useMadeFrom(target: CompareTarget | null): string | null {
  const [history] = useAnswer(() => (target ? api.lineage.history(target.kind, target.id, target.project ?? null) : null),
    [target?.kind, target?.id, target?.project], { empty: null });
  // An answer for the picture before stays only until this one's comes.
  return target && history && history.recorded && String(history.item?.id) === String(target.id) ? madeFromSrc(history.item) : null;
}

export type ViewerCompare = { source: string | null; shown: CompareShown; setShow: (show: CompareShow) => void; toggle: () => boolean; hold: (isHeld: boolean) => void };

// The source of the still on the stage, what is shown of it, and c's toggle (false with no source).
export function useViewerCompare(target: CompareTarget | null): ViewerCompare {
  const source = useMadeFrom(target);
  const [show, setShow] = usePref<CompareShow>("viewer.compare", "this", { valid: (value) => SHOWS.some((each) => each === value) });
  const toggle = (): boolean => {
    if (!source) return false;
    setShow((now) => (now === "split" ? "this" : "split"));
    return true;
  };
  const [isHeld, hold] = useState(false);
  return { source, shown: !source ? "this" : isHeld ? "source" : show, setShow, toggle, hold };
}

export function CompareSwitch({ compare }: { compare: ViewerCompare }): JSX.Element {
  return <Segmented label={t("show")} value={compare.shown === "source" ? "this" : compare.shown} onChange={compare.setShow}
    options={[["this", t("this")], ["split", t("before / after")], ["side", t("side by side")]]} />;
}

// The still against its source, as the switch says; null while it shows the still alone.
export function CompareStage({ src, compare }: { src: string; compare: ViewerCompare }): JSX.Element | null {
  if (!compare.source || compare.shown === "this") return null;
  if (compare.shown === "source") return <img class="lbx-img" src={compare.source} alt={t("what it was made from")} />;
  return <BeforeAfter className="lbx-ba" before={compare.source} after={src} view={compare.shown === "side" ? "side" : "split"} />;
}
