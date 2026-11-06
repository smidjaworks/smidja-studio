// The "source image" field of the generate step, for a workflow that starts from a
// picture. One image for every prompt, or a different one for each: the person
// switches between the two, and the choices of the other mode are kept so a
// switch back loses nothing. One per prompt is a filmstrip: a row per prompt and, beside it,
// the selected row's picture with the prompt its clip was written from (the base). Its button
// opens the picker dialog; what is chosen there lands on the row and the selection moves on.
//
// A picture need not be a render: a file dropped or pasted on the field, or one from the
// library, is kept in the project (shared/kept_sources.tsx) and chosen by its `ref:` id like a render's.
//
// An encoder that takes several pictures (Qwen-Image edit's `images.image_N`) says which one it works
// on (`role: "edit"`, the picture to edit) and which it only reads beside it (`"reference"`, optional):
// the field is named by that role, else by the node's title.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { imageFilesOf, useFileDrop } from "../lib/hooks.js";
import { keptWord } from "../shared/kept_sources.js";
import type { KeptPicture, KeptSources } from "../shared/kept_sources.js";
import { ChipGroup } from "../ui/chip.js";
import { t } from "../lib/i18n.js";
import { FilmRow, SourceDetail, SlotThumb, nextEmpty, padded, placeOn, placedText } from "./generate_filmstrip.js";
import type { PlacedNote } from "./generate_filmstrip.js";

export type Source = Schema<"SourceField">;
export type Prompt = Schema<"Prompt">;
// A picture a slot can hold: a render, or a picture kept from disk or the library.
export type SlotPicture = { id: string; kept?: boolean; from?: string; label?: string; prompt?: string; file?: string };
// What was chosen for a node: one image for every prompt, or one for each (by the prompt's place).
export type Slot = { mode: "all" | "each"; one: string | null; many: Record<number, string> };
type Many = Slot["many"];

/** What a source field is called: its role in the pipeline when the graph tells, else its node's title. */
export function sourceLabel(source: Source): string {
  if (source.role === "edit") return t("picture to edit");
  if (source.role === "reference") {
    return source.position ? t("reference · image {n} in the prompt", { n: source.position }) : t("reference");
  }
  return source.label;
}

type SourceFieldProps = {
  source: Source;
  slot: Slot;
  prompts: Prompt[];
  images: SlotPicture[];
  imageOf: (id: string | null | undefined) => SlotPicture | null;
  disabled: boolean;
  onMode: (mode: Slot["mode"]) => void;
  onChoose: (index?: number, onChosen?: (id: string) => void) => void;
  onMany: (many: Many) => void;
  onOne: (id: string) => void;
  fromPrompts: Record<number, string> | null;
  keep: KeptSources;
  onToGallery: (picture: KeptPicture) => void;
  onError: (error: unknown) => void;
  pasteHere?: boolean;
  warn?: boolean;
  onTakeOut?: (() => void) | null;
};

// A picture pasted while nothing that takes text has the focus; a picker's own paste comes first.
function usePasteHere(isOn: boolean, take: (files: File[]) => void): void {
  useEffect(() => {
    if (!isOn) return undefined;
    const handlePaste = (event: ClipboardEvent) => {
      const target = event.target as Element | null; // a paste's target is an element of the page
      if (event.defaultPrevented || (target && target.closest && target.closest("input, textarea, [contenteditable]"))) return;
      const files = imageFilesOf(event);
      if (!files.length) return;
      event.preventDefault();
      take(files);
    };
    document.addEventListener("paste", handlePaste);
    return () => document.removeEventListener("paste", handlePaste);
  });
}

// The filmstrip's selected row, and what puts pictures on rows: one chosen, the rest filled with
// it, the renders in turn, or files from disk (on the one picture, or on the rows from `start`).
function useSourceField({ slot, prompts, images, onMany, onOne, keep, onError, pasteHere = false, disabled }: SourceFieldProps) {
  const [selected, setSelected] = useState(0);
  const [note, setNote] = useState<PlacedNote | null>(null);
  const at = Math.min(selected, Math.max(0, prompts.length - 1));
  const { many } = slot;
  const isEach = slot.mode === "each";
  const assign = (id: string) => {
    const next = { ...many, [at]: id };
    onMany(next);
    setSelected(nextEmpty(next, prompts.length, at));
  };
  const fillRest = () => {
    const id = many[at] || Object.values(many).filter(Boolean).pop();
    if (!id) return;
    onMany(Object.fromEntries(prompts.map((_, i) => [i, many[i] || id])));
  };
  const cycle = () => { if (images.length) onMany(Object.fromEntries(prompts.map((_, i) => [i, images[i % images.length].id]))); };
  const takeOne = (files: File[]) => keep.keepFile(files[0]).then((picture) => onOne(picture.id)).catch(onError);
  const takeRows = (start: number, files: File[]) => keep.keepFiles(files).then((pictures) => {
    const { next, rows } = placeOn(many, prompts.length, start, pictures.map((picture) => picture.id));
    onMany(next);
    setSelected(nextEmpty(next, prompts.length, rows.length ? rows[rows.length - 1] : start));
    setNote(pictures.length > 1 ? { text: placedText(rows, pictures.length - rows.length), before: many } : null);
  }).catch(onError);
  usePasteHere(pasteHere && !disabled, (files) => (isEach ? takeRows(at, files) : takeOne(files)));
  return { at, setSelected, note, setNote, isEach, assign, fillRest, cycle, takeOne, takeRows };
}

type Field = ReturnType<typeof useSourceField>;

type OneRowProps = { label: string; one: SlotPicture | null; disabled: boolean; field: Field; onChoose: () => void; onToGallery: (picture: KeptPicture) => void };

// One picture for every prompt: its thumb (a drop or a paste lands on it), and its prompt or where it came from.
function OneRow({ label, one, disabled, field, onChoose, onToGallery }: OneRowProps): JSX.Element {
  const [isOver, drop] = useFileDrop(field.takeOne, disabled);
  return <div class={"source-row source-drop" + (isOver ? " over" : "")} {...drop}
    aria-label={t("{name}: drop or paste a picture here", { name: label })}>
    <SlotThumb image={one} text={isOver ? t("drop") : t("none")} />
    <button class="btn tonal" disabled={disabled} onClick={onChoose}>
      {one ? t("change") : t("choose from assets")}</button>
    {one && one.kept
      ? <span class="source-own">
          <span class="source-kept" aria-label={t("where the picture is from")}>{keptWord(one)} · {one.label}</span>
          {/* a picture with `kept` set is one kept from disk or the library */}
          <button type="button" class="btn text small" disabled={disabled} onClick={() => onToGallery(one as KeptPicture)}>{t("add to assets")}</button></span>
      : one && <span class="source-own" title={one.prompt}>
          <span class="source-detail-head">{t("picture's prompt")}</span>
          <span class="source-own-text" aria-label={t("picture's prompt")}>{one.prompt}</span></span>}
  </div>;
}

type FilmstripProps = Pick<SourceFieldProps, "prompts" | "images" | "imageOf" | "disabled" | "onChoose" | "onMany"> & {
  many: Many; field: Field; isAsWritten: (index: number) => boolean;
};

// One picture per prompt: a row each, and beside them the selected row's picture and the tools.
function Filmstrip({ prompts, images, imageOf, disabled, onChoose, onMany, many, field, isAsWritten }: FilmstripProps): JSX.Element {
  const { at, note } = field;
  const [isOver, drop] = useFileDrop((files) => field.takeRows(at, files), disabled);
  return <div class="filmstrip">
    <ul class="source-list" aria-label={t("prompts")}>
      {prompts.map((prompt, index) => <FilmRow key={index} index={index} prompt={prompt} image={imageOf(many[index])}
        isOn={index === at} disabled={disabled} isAsWritten={isAsWritten(index)}
        onSelect={() => field.setSelected(index)} onFiles={(files) => field.takeRows(index, files)} />)}
    </ul>
    <div class={"filmstrip-side source-drop" + (isOver ? " over" : "")} {...drop}>
      <div class="source-choose">
        <button class="btn tonal" disabled={disabled || !prompts[at]} onClick={() => onChoose(at, field.assign)}>
          {many[at] ? t("change prompt {n}'s picture…", { n: padded(at) }) : t("choose prompt {n}'s picture…", { n: padded(at) })}</button>
        <span class="source-hint">{t("or drop or paste pictures from disk")}</span>
      </div>
      {prompts[at] && <SourceDetail index={at} prompt={prompts[at]} image={imageOf(many[at])} isAsWritten={isAsWritten(at)} />}
      {note && <div class="source-note" role="status">{note.text}
        <button type="button" class="btn text small" onClick={() => { onMany(note.before); field.setNote(null); }}>{t("undo")}</button></div>}
      <div class="source-tools">
        <button class="btn tonal small" disabled={disabled} onClick={field.fillRest}>{t("fill the rest with this one")}</button>
        <button class="btn tonal small" disabled={disabled || !images.length} onClick={field.cycle}>{t("cycle through the renders")}</button>
        <button class="btn text small" disabled={disabled} onClick={() => onMany({})}>{t("clear all")}</button>
      </div>
    </div>
  </div>;
}

// `onChoose(index, onChosen)` opens the picker for a row (no index: the one picture), and
// hands `onChosen(id)` back with what was chosen. `fromPrompts` is {prompt index: render id} when the prompts carry the picture each starts
// from; a row still on its own picture says "from prompt". `keep` is useKeptSources(); `onOne`
// sets the one picture for every prompt; `pasteHere` takes a picture pasted anywhere on the page
// (the picture to edit of a pipeline with several). `warn` draws it as the slot the render waits on
// (amber, "needed to render"); `data-node` lets the render bar's blocker find it. `onTakeOut`, for
// an optional reference, hides the field again and clears its choice.
export function SourceField(props: SourceFieldProps): JSX.Element {
  const { source, slot, prompts, imageOf, disabled, onMode, onChoose, fromPrompts, onToGallery, warn = false, onTakeOut = null } = props;
  const label = sourceLabel(source);
  const field = useSourceField(props);
  const { many } = slot;
  const isAsWritten = (index: number) => !!fromPrompts && field.isEach && !!many[index] && fromPrompts[index] === many[index];
  const filled = fromPrompts ? prompts.filter((_, i) => isAsWritten(i)).length : 0;
  return <div class={"source-field" + (warn ? " warn" : "")} data-node={source.node}>
    <div class="source-head">
      <span class="source-label">{label}{warn && <span class="source-needed"> {t("· needed to render")}</span>}</span>
      {filled > 0 && <span class="source-from" title={t("the pictures the clip prompts were written from")}>{t("filled from prompts · {n} of {count}", { n: filled, count: prompts.length })}</span>}
      <ChipGroup className="handoff-choices" label={t("{name}: which images", { name: label })} value={field.isEach ? "each" : "all"}
        onChange={onMode} disabled={disabled} options={[["all", t("same for every prompt")], ["each", t("one per prompt")]]} />
      {onTakeOut && <><span class="grow"></span>
        <button type="button" class="btn text small" disabled={disabled} onClick={onTakeOut}>{t("take out")}</button></>}
    </div>
    {!field.isEach
      ? <OneRow label={label} one={imageOf(slot.one)} disabled={disabled} field={field} onChoose={() => onChoose()} onToGallery={onToGallery} />
      : <Filmstrip {...props} many={many} field={field} isAsWritten={isAsWritten} />}
  </div>;
}
