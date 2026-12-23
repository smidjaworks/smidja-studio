// What an edit render made, as tiles (shared/edit_render.tsx holds the run): make moves' clips,
// change view's views and clips, the missing directions, a frame set's edit. A tile shows what it
// holds (todo canvas 2026-11-15, 3A): a clip plays in place while pointed at or focused, a click
// enlarges it in the viewer, and where one is picked the tick in its corner picks it. Its caption
// says its seed and, for a clip, its length. `RunCompare` is the *compare N…* a run's head offers
// once two of its renders have landed.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { useAnswer } from "../lib/hooks.js";
import { ImageTile } from "./imagetile.js";
import { RenderLightbox } from "./lightbox.js";
import { useRenders } from "./renders.js";
import { CompareView } from "./compare_view.js";
import type { EditItem, EditRun } from "./edit_render.js";
import { COMPARE_MAX, COMPARE_MIN } from "./compare_limits.js";
import * as api from "../lib/api.js";
import { indexById } from "../lib/collections.js";
import { classes } from "../lib/format.js";
import { t } from "../lib/i18n.js";

// The most renders the compare view lays side by side.

// How long each clip is, by its render: asked once, however often its tile is drawn.
const clipLengths = new Map<string, Promise<number>>();
const lengthOf = (id: string): Promise<number> => {
  if (!clipLengths.has(id)) {
    clipLengths.set(id, api.generate.clip(id).then((info) => info.seconds));
    // A clip that could not be read is asked again the next time.
    clipLengths.get(id)!.catch(() => clipLengths.delete(id));
  }
  return clipLengths.get(id)!;
};

// A finished clip's length in seconds; null for a picture, and until the server has said.
function useClipLength(id: string | null): number | null {
  const [seconds] = useAnswer(() => (id ? lengthOf(id) : null), [id], { empty: null });
  return id ? seconds : null;
}

// "seed 362603485 · 3.0 s": what a result is; its place in the run when it has neither.
function resultCaption(item: Pick<EditItem, "index" | "seed">, seconds: number | null): string {
  const parts = [
    item.seed != null ? t("seed {seed}", { seed: item.seed }) : "",
    seconds ? t("{n} s", { n: seconds.toFixed(1) }) : "",
  ].filter(Boolean);
  return parts.length ? parts.join(" · ") : t("image {n}", { n: item.index + 1 });
}

type ResultTileProps = {
  item: EditItem; isChosen: boolean; isLooked: boolean;
  onChoose?: ((imageId: string) => void) | null; onOpen: (imageId: string) => void; onLook?: ((imageId: string) => void) | null;
};

// One image of a run: queued, running, failed, or there to play, enlarge, pick and look at.
function ResultTile({ item, isChosen, isLooked, onChoose, onOpen, onLook }: ResultTileProps): JSX.Element {
  const readyId = item.status === "done" && item.image_id ? item.image_id : null;
  const seconds = useClipLength(readyId && item.media === "video" ? readyId : null);
  return <div class={"fedit-result" + (isChosen ? " on" : "") + (isLooked ? " looked" : "")}>
    <ImageTile compact enlarge status={item.status} item={item} error={item.error}
      src={readyId ? api.generate.thumbUrl(readyId, 520) : undefined}
      playSrc={readyId ? api.generate.imageUrl(readyId) : undefined}
      caption={resultCaption(item, seconds)} picked={isChosen}
      onOpen={readyId ? () => onOpen(readyId) : undefined}
      onPick={onChoose && readyId ? () => onChoose(readyId) : undefined}
      onLook={onLook && readyId ? () => onLook(readyId) : undefined} lookLabel={t("compare it with what went in")} /></div>;
}

type EditTilesProps = {
  run: Pick<EditRun, "items" | "total">;
  chosen?: string | null;
  onChoose?: ((imageId: string) => void) | null;
  looked?: string | null;
  onLook?: ((imageId: string) => void) | null;
  className?: string;
};

// A run's items; before any has started, a queued one for each it will make.
const itemsOf = (run: EditTilesProps["run"]): EditItem[] =>
  (run.items.length ? run.items : [...Array(run.total).keys()].map((index) => ({ index, status: "queued" })));

const isDone = (item: EditItem): boolean => item.status === "done" && !!item.image_id;

// A run's items with what the held renders say of them. A run settled from the line (its dialog
// was closed while it rendered, as make moves' always is, or the page was reloaded) knows its
// renders by id only: their seeds, and what they are (a clip is told from a picture by it, never
// guessed), are read from the project once.
function useRunItems(run: EditTilesProps["run"]): EditItem[] {
  const items = itemsOf(run);
  const unsaid = items.filter((item) => isDone(item) && (item.seed == null || !item.media)).map((item) => item.image_id).join(" ");
  const [held] = useRenders(!!unsaid, [unsaid]);
  if (!held) return items;
  const byId = indexById(held);
  return items.map((item) => {
    const image = item.image_id ? byId.get(item.image_id) : null;
    return image ? { ...item, seed: item.seed ?? image.seed, media: item.media || image.media } : item;
  });
}

/**
 * A run's images as tiles, queued ones too. A finished one is clicked to enlarge it; with
 * `onChoose`, the tick in its corner chooses it (one of them: `chosen`). With `onLook`, a click
 * looks at it instead (ringed while it is `looked`), and its enlarge button enlarges it.
 */
export function EditTiles({ run, chosen, onChoose, looked = null, onLook = null, className = "" }: EditTilesProps): JSX.Element {
  const [openId, setOpenId] = useState<string | null>(null);
  const shown = useRunItems(run);
  const doneIds = shown.filter(isDone).map((item) => item.image_id as string);
  return <div class={classes("fedit-results", className)}>
    {shown.map((item) => <ResultTile key={item.index} item={item} onChoose={onChoose} onOpen={setOpenId} onLook={onLook}
      isChosen={!!onChoose && !!item.image_id && chosen === item.image_id}
      isLooked={!!onLook && !!item.image_id && looked === item.image_id} />)}
    {openId && <RenderLightbox ids={doneIds} id={openId} onClose={() => setOpenId(null)} />}
  </div>;
}

type RunCompareProps = { run: Pick<EditRun, "items"> };

// *compare N…* over a run's finished renders, side by side (clips play); nothing under two.
export function RunCompare({ run }: RunCompareProps): JSX.Element | null {
  const [isOpen, setOpen] = useState(false);
  const items = useRunItems({ items: run.items, total: 0 })
    .filter(isDone)
    .slice(0, COMPARE_MAX)
    .map((item) => ({ id: item.image_id as string, media: item.media, seed: item.seed }));
  if (items.length < COMPARE_MIN) return null;
  return <>
    <button type="button" class="btn text small run-compare" onClick={() => setOpen(true)}>{t("compare {n}…", { n: items.length })}</button>
    {isOpen && <CompareView items={items} onClose={() => setOpen(false)} />}
  </>;
}
