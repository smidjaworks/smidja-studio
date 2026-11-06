// The filmstrip's parts (generate_sources.tsx): a picture's thumb, the selected row's detail, one
// prompt's row, and where files from disk land on the rows.

import type { JSX } from "preact";
import { useFileDrop } from "../lib/hooks.js";
import { SourcePicture as Shown, keptWord } from "../shared/kept_sources.js";
import { pad } from "../lib/format.js";
import type { Prompt, Slot, SlotPicture } from "./generate_sources.js";
import { t, tn } from "../lib/i18n.js";

type Many = Slot["many"];

export const padded = (index: number): string => pad(index + 1);

export function SlotThumb({ image, text }: { image: SlotPicture | null; text?: string }): JSX.Element {
  return <div class={"source-thumb" + (image ? " has" : "")}>
    {image ? <Shown image={image} w={128} /> : text || t("none")}
  </div>;
}

type SourceDetailProps = { index: number; prompt: Prompt; image: SlotPicture | null; isAsWritten: boolean };

// The selected row's picture, its prompt, and the base it was written from: the picture's own
// prompt, or the one edited on the prompts step. A picture chosen here instead of the one the
// prompt was written from is not what the clip was written from, so it says whose prompt it is.
// A kept picture has no prompt of its own and says where it came from.
export function SourceDetail({ index, prompt, image, isAsWritten }: SourceDetailProps): JSX.Element | null {
  const base = prompt.source && prompt.source.prompt;
  const isOwn = isAsWritten || (!image && !!base);
  if (!image && !base) return null;
  return <section class="source-detail" aria-label={t("the selected prompt's picture")}>
    {image && <Shown image={image} w={260} />}
    <div class="source-detail-text">
      <span class="source-detail-head">{t("prompt {n}", { n: padded(index) })}{prompt.label ? " · " + prompt.label : ""}</span>
      <p class="source-detail-prompt">{prompt.prompt}</p>
      {image && image.kept
        ? <><span class="source-detail-head">{t("picture")}</span>
            <p class="source-detail-base source-kept-text">{keptWord(image)} · {image.label} {t("(no prompt of its own)")}</p></>
        : <><span class="source-detail-head">{isOwn ? t("written from") : t("picture's prompt")}{isOwn && image && base !== image.prompt
            ? <> <span class="source-detail-edited">{t("· edited on the prompts step")}</span></> : ""}</span>
          <p class="source-detail-base" aria-label={isOwn ? t("written from") : t("picture's prompt")}>{isOwn ? base : image?.prompt}</p></>}
    </div>
  </section>;
}

// The first prompt after `from` (wrapping round) that has no image yet.
export function nextEmpty(many: Many, count: number, from: number): number {
  for (let step = 1; step <= count; step += 1) {
    const index = (from + step) % count;
    if (!many[index]) return index;
  }
  return from;
}

// Pictures put on rows from `start`: the first on that row whatever it held, the rest on the
// empty rows after it. Returns the rows used; pictures past the last row are not used.
export function placeOn(many: Many, count: number, start: number, ids: string[]): { next: Many; rows: number[] } {
  const next = { ...many };
  const rows: number[] = [];
  ids.forEach((id, k) => {
    let index = k === 0 ? start : rows[rows.length - 1] + 1;
    if (k > 0) while (index < count && next[index]) index += 1;
    if (index >= count) return;
    next[index] = id;
    rows.push(index);
  });
  return { next, rows };
}

// What files from disk put on the rows say, with the rows as they were for its undo.
export type PlacedNote = { text: string; before: Many };

export const placedText = (rows: number[], left: number): string =>
  tn(rows.length, "{n} picture from disk put on prompt {list}", "{n} pictures from disk put on prompts {list}", { list: rows.map(padded).join(", ") })
  + (left > 0 ? " · " + t("{n} more than the empty rows, not used", { n: left }) : "");

type FilmRowProps = {
  index: number; prompt: Prompt; image: SlotPicture | null; isOn: boolean; disabled: boolean; isAsWritten: boolean;
  onSelect: () => void; onFiles: (files: File[]) => void;
};

// One prompt's row of the filmstrip: a click selects it, files dropped on it go on it (and, when
// several, on the empty rows after it).
export function FilmRow({ index, prompt, image, isOn, disabled, isAsWritten, onSelect, onFiles }: FilmRowProps): JSX.Element {
  const [isOver, drop] = useFileDrop(onFiles, disabled);
  const state = image ? (isAsWritten ? t("from prompt") : image.kept ? keptWord(image) : t("chosen")) : isOn ? t("choosing…") : t("needs an image");
  return <li {...drop}>
    <button type="button" class={"source-row pick" + (isOn ? " on" : "") + (isOver ? " over" : "")} aria-pressed={isOn}
      disabled={disabled} onClick={onSelect} data-needs={image ? undefined : ""}
      aria-label={image ? t("prompt {n}: {text}, has an image", { n: index + 1, text: prompt.label || prompt.prompt })
        : t("prompt {n}: {text}, needs an image", { n: index + 1, text: prompt.label || prompt.prompt })}>
      <span class="source-n">{padded(index)}</span>
      <SlotThumb image={image} text={isOver ? t("drop") : isOn ? "…" : t("none")} />
      <span class="source-text" title={prompt.prompt}>{isOver ? t("drop to put on prompt {n}", { n: padded(index) }) : prompt.label || prompt.prompt}</span>
      <span class={"source-state " + (image ? (image.kept && !isAsWritten ? "kept" : "ok") : "warn")}>{state}</span>
    </button>
  </li>;
}
