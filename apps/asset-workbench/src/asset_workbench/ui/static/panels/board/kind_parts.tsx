// What KINDS (kinds.tsx) draws for each kind: the body in a thing's frame (a sticky written in
// place, a page's card, a swatch's colours, a picture), the bar over it while it alone is selected,
// and its thumbnail in the list. A drawing's body is ink.tsx's `Ink`.

import type { JSX } from "preact";
import { useLayoutEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { clamp } from "../../lib/format.js";
import { Markdown } from "../../lib/markdown.js";
import { keyOf } from "../../lib/keymap.js";
import { knob } from "../../lib/knobs.js";
import { Segmented } from "../../ui/toggles.js";
import { MenuButton } from "../../ui/menus.js";
import { ColorBox } from "../../ui/color_box.js";
import { TextArea } from "../../ui/fields.js";
import { Chip } from "../../ui/chip.js";
import { IconPlus } from "../../ui/icons.js";
import { t, tn } from "../../lib/i18n.js";
import { isMoving, pictureUrl } from "./model.js";
import type { GroupItem, InkItem, ItemPatch, NoteItem, PictureItem, SwatchItem } from "./model.js";
import { PageCard } from "./page.js";
import { MovingBar, MovingPicture } from "./live.js";
import { SIZES } from "./ink_model.js";
import { widthOptions } from "./ink.js";
import { MAX_COLOURS, addItems, addTo } from "./swatch_model.js";
import type { BodyProps, KindContext } from "./kinds.js";

// A new note's or page's size, [w, h], from settings › behaviour.
export const sizeOf = (isPageSize: boolean): [number, number] =>
  knob("board", isPageSize ? "page_size" : "note_size", isPageSize ? [520, 420] : [220, 140]);
// A note made a page grows to a page's size; made a note again it keeps its size.
export const asPage = (item: NoteItem, isOn: boolean): ItemPatch => {
  const [w, h] = sizeOf(true);
  return { page: isOn || undefined, ...(isOn && item.w < w * 0.8 ? { w, h } : {}) };
};

// Wheel and press inside a note being written stay the note's: the board neither zooms nor drags.
const keep = (e: Event) => e.stopPropagation();

const wordsIn = (text: string | null): number => (text ?? "").split(/\s+/).filter(Boolean).length;

// How many words of a note lie under its frame's foot: a block wholly below it counts whole, the
// one it cuts by the part of it hidden. 0 when the text fits.
function hiddenWords(read: HTMLElement): number {
  if (read.scrollHeight <= read.clientHeight + 1) return 0;
  const foot = read.getBoundingClientRect().bottom;
  let hidden = 0;
  for (const block of read.querySelectorAll(".md > *")) {
    const box = block.getBoundingClientRect();
    const under = clamp((box.bottom - foot) / (box.height || 1), 0, 1);
    hidden += wordsIn(block.textContent) * under;
  }
  return Math.max(1, Math.round(hidden));
}

// What a sticky cannot show of its text, measured once it is drawn and when the text or frame changes.
function useHiddenWords(item: NoteItem) {
  const readRef = useRef<HTMLDivElement | null>(null);
  const [hidden, setHidden] = useState(0);
  useLayoutEffect(() => { if (readRef.current) setHidden(hiddenWords(readRef.current)); }, [item.text, item.w, item.h]);
  return { readRef, hidden };
}

// A sticky read: it never scrolls (note scrollbar canvas 2026-11-05, D). Text past its frame fades
// out at the foot, with how many words are left; a long text is what a page is for.
function NoteRead({ item, mdOpts }: Pick<BodyProps<NoteItem>, "item" | "mdOpts">): JSX.Element {
  const { readRef, hidden } = useHiddenWords(item);
  return (
    <>
      <div ref={readRef} class={"bd-note-read" + (hidden ? " more" : "")}><Markdown text={item.text} opts={mdOpts ?? undefined} /></div>
      {hidden > 0 && <span class="bd-note-more mono">{tn(hidden, "{n} more word", "{n} more words")}</span>}
    </>
  );
}

// A sticky is written in place; a page is a card here and is written in its drawer (page.tsx).
export function NoteBody({ item, editing, zoom, onText, onDone, mdOpts }: BodyProps<NoteItem>): JSX.Element {
  if (item.page) return <PageCard item={item} zoom={zoom} mdOpts={mdOpts} />;
  if (!editing) return <NoteRead item={item} mdOpts={mdOpts} />;
  return <TextArea bare autoFocus className="bd-note-text" value={item.text} spellcheck={false}
    label={t("the note, in markdown")} onInput={(e) => onText(e.currentTarget.value)}
    onPointerDown={keep} onWheel={keep}
    onKeyDown={(e) => { e.stopPropagation(); if (e.key === "Escape") onDone(); }} onBlur={onDone} />;
}

export function SwatchBody({ item }: BodyProps<SwatchItem>): JSX.Element {
  return (
    <div class="bd-swatch">
      {item.colours.length === 0 && <span class="hint">{t("no colours yet")}</span>}
      {item.colours.map((colour, i) => <span key={i} class="bd-colour" style={`background:${colour}`}
        title={item.names?.[i] ? `${item.names[i]} ${colour}` : colour}></span>)}
    </div>
  );
}

// A still picture, or what is left of it: one whose file no longer answers (its asset was removed
// for good, its file deleted) keeps its place on the board as a dashed frame that says so, as a
// character card whose character went does, rather than the browser's broken image.
function StillPicture({ item, zoom }: Pick<BodyProps<PictureItem>, "item" | "zoom">): JSX.Element {
  const src = pictureUrl(item, item.w * zoom > 300 ? 0 : 400);
  const [goneSrc, setGoneSrc] = useState<string | null>(null);
  if (goneSrc === pictureUrl(item)) return <div class="bd-picture-gone" role="img" aria-label={t("{name}: its picture is gone", { name: item.name || t("picture") })}><Chip className="warn">{t("its picture is gone")}</Chip></div>;
  return <img src={src} alt={item.name || t("picture")} draggable={false} onError={() => setGoneSrc(pictureUrl(item))} />;
}

// A picture that moves (a library animation, a sheet) is drawn playing (live.tsx); its name stays under it.
export function PictureBody({ item, zoom }: BodyProps<PictureItem>): JSX.Element {
  return (
    <>
      {isMoving(item) ? <MovingPicture item={item} zoom={zoom} />
        : <StillPicture item={item} zoom={zoom} />}
      {item.name && <span class="bd-caption">{item.name}</span>}
    </>
  );
}

// ---- the bars ----

type BarProps<I> = { item: I; ctx: KindContext };

export function NoteBar({ item, ctx }: BarProps<NoteItem>): JSX.Element {
  return (
    <>
      <Segmented label={t("note or page")} value={item.page ? "page" : "note"} options={[["note", t("note")], ["page", t("page")]]}
        onChange={(value: string) => ctx.patch(asPage(item, value === "page"))} />
      <button type="button" class="btn tonal small" onClick={ctx.edit}>{item.page ? t("open") : t("write")} <kbd>{keyOf("board", "write")}</kbd></button>
    </>
  );
}

export function PictureBar({ item, ctx }: BarProps<PictureItem>): JSX.Element {
  if (isMoving(item)) return <MovingBar item={item} ctx={ctx} />;
  return (
    <>
      <span class="hint">{t("picture")}</span>{ctx.nameField}
      <button type="button" class="btn tonal small" onClick={ctx.coloursFrom}>{t("its colours")}</button>
      <MenuButton label={t("make")} title={t("make from this picture")} caret items={ctx.becomes} onPick={ctx.make} />
    </>
  );
}

export function SwatchBar({ item, ctx }: BarProps<SwatchItem>): JSX.Element {
  const handleAdd = (id: string) => addTo(id, item, { pictures: ctx.pictures, coloursOf: ctx.colours, patch: ctx.patch })
    .then((at) => { if (at >= 0) ctx.edit(); });
  return (
    <>
      <span class="hint">{tn(item.colours.length, "{n} colour", "{n} colours")}</span>
      <button type="button" class="btn tonal small" onClick={ctx.edit}>{t("colours…")} <kbd>{keyOf("board", "write")}</kbd></button>
      <MenuButton label={t("add a colour")} title={t("add a colour")} icon={<IconPlus size="md" />}
        disabled={item.colours.length >= MAX_COLOURS} items={addItems(item, ctx.pictures)} onPick={handleAdd} />
    </>
  );
}

// A drawing's colour and width are changed for all its strokes at once; the changes one picker
// drag makes are one step of undo.
let recolouring: { id: string | null; at: number } = { id: null, at: 0 };
const quietly = (id: string) => {
  const now = Date.now();
  const isQuiet = recolouring.id === id && now - recolouring.at < 1500;
  recolouring = { id, at: now };
  return { history: !isQuiet };
};
// The width all the drawing's strokes share (0-2), or null when they differ.
const widthOf = (item: InkItem): number | null => {
  const first = item.strokes[0];
  const at = SIZES[first.pen].indexOf(first.size);
  return at >= 0 && item.strokes.every((stroke) => stroke.size === SIZES[stroke.pen][at]) ? at : null;
};

export function InkBar({ item, ctx }: BarProps<InkItem>): JSX.Element {
  const colour = item.strokes.find((stroke) => stroke.pen !== "highlighter")?.colour || item.strokes[0].colour;
  const handleColour = (e: { currentTarget: { value: string } }) => {
    const next = e.currentTarget.value.toLowerCase();
    ctx.patch({ strokes: item.strokes.map((stroke) => ({ ...stroke, colour: next })) }, quietly(item.id));
  };
  return (
    <>
      <span class="hint">{t("drawing")} · {tn(item.strokes.length, "{n} stroke", "{n} strokes")}</span>
      <button type="button" class="btn tonal small" onClick={ctx.draw}>{t("draw into")} <kbd>{keyOf("board", "write")}</kbd></button>
      <ColorBox label={t("the colour of all its strokes")} value={colour}
        palette={() => ctx.boardColours} paletteLabel={t("on this board")} onInput={handleColour} />
      <Segmented label={t("width")} value={widthOf(item)} options={widthOptions()}
        onChange={(at: number) => ctx.patch({ strokes: item.strokes.map((stroke) => ({ ...stroke, size: SIZES[stroke.pen][at] })) })} />
      <button type="button" class="btn text small danger" onClick={ctx.remove}>{t("remove")}</button>
    </>
  );
}

export function GroupBar({ item, ctx }: BarProps<GroupItem>): JSX.Element {
  return <><span class="hint">{t("group")} · {tn(ctx.count(item.id), "{n} thing", "{n} things")}</span>{ctx.nameField}</>;
}

// ---- the list's thumbnails ----

export function PictureThumb({ item }: { item: PictureItem }): JSX.Element {
  return <img class="layer-thumb fill" src={pictureUrl(item, 200)} alt="" draggable={false} />;
}

// Its colours side by side, as on the board: colours that are data.
export function SwatchThumb({ item }: { item: SwatchItem }): JSX.Element {
  return <span class="layer-thumb bd-list-swatch">{(item.colours || []).slice(0, 6).map((colour) => <i style={`background:${colour}`}></i>)}</span>;
}
