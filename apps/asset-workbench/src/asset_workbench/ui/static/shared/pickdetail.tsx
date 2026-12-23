// What a picture was made from, where one is chosen: a pane beside the grid with the whole prompt
// of the one pointed at. For a clip, the
// picture's prompt is what its clip prompt is written from, so it is worth reading first.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { copyText } from "../lib/download.js";
import { IconCopy, IconText } from "../ui/icons.js";
import { EmptySlot } from "../ui/empty.js";
import { useBanner } from "../ui/banner.js";
import { Thumb, thumbRef } from "./thumb.js";
import type { PickerPicture } from "./thumb.js";
import { pad } from "../lib/format.js";
import { t, tn } from "../lib/i18n.js";

// A picture a pane can follow: a render (its prompt, seed, place in the run) or a frame set.
export type DetailPicture = PickerPicture & {
  key?: string;
  prompt?: string | null;
  prompt_index?: number | null;
  seed?: number | null;
  count?: number;
  group?: string;
};

type PickDetailProps = { img: DetailPicture | null | undefined; hint?: string };

// `img` is the picture pointed at (hovered or focused), else the last one clicked.
export function PickDetail({ img, hint = t("point at a picture to read the prompt it was made from") }: PickDetailProps): JSX.Element {
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const showBanner = useBanner();
  if (!img) return <aside class="pick-detail empty" aria-label={t("the picture's prompt")}><EmptySlot icon={IconText}>{hint}</EmptySlot></aside>;
  const handleCopy = async () => {
    if (await copyText(img.prompt || "")) setCopiedId(img.id);
    else showBanner.error(t("could not copy"));
  };
  return <aside class="pick-detail" aria-label={t("the picture's prompt")}>
    <Thumb item={thumbRef(img)} w={320} lazy={false} />
    <div class="pick-detail-head">
      {img.prompt_index != null && <span class="mono">{t("prompt {n}", { n: pad(img.prompt_index + 1) })}</span>}
      {img.seed != null && <span class="mono">{t("seed {seed}", { seed: img.seed })}</span>}
      {img.from === "frameset" && <span class="mono">{tn(img.count ?? 0, "{n} frame", "{n} frames")} · {img.group}</span>}
      <span class="grow"></span>
      {img.prompt && <button type="button" class="btn text small" onClick={handleCopy}>
        <IconCopy size="sm" /> {copiedId === img.id ? t("copied") : t("copy")}</button>}
    </div>
    <p class="pick-detail-prompt">{img.prompt || (img.from === "frameset" ? img.id : t("This picture has no prompt; it is described before its clip prompt is written."))}</p>
  </aside>;
}

// The hover and focus handlers a tile spreads, so its pane follows it.
export type PointHandlers = { onMouseEnter: () => void; onMouseLeave: () => void; onFocus: () => void; onBlur: () => void };

// The picture a pane follows: the one pointed at, else the last one clicked.
export function usePointed<T extends { key?: string; id: string }>(images: ReadonlyArray<T>) {
  const [pointed, setPointed] = useState<string | null>(null);
  const [clicked, setClicked] = useState<string | null>(null);
  const shown = images.find((image) => (image.key || image.id) === (pointed || clicked)) || null;
  const handlers = (id: string): PointHandlers => ({
    onMouseEnter: () => setPointed(id), onMouseLeave: () => setPointed(null),
    onFocus: () => setPointed(id), onBlur: () => setPointed(null),
  });
  return { shown, handlers, clicked: setClicked };
}
