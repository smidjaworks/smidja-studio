// The prompts step follows the chosen pipeline. An image pipeline is written for in words, as
// it always was. A video pipeline that starts from a picture is written for from pictures: the
// person chooses renders, and each becomes one clip prompt written from the prompt that made
// it, keeping that render as the row's `source` so generate starts the clip from it. A video
// pipeline without a picture to start from takes words, written for a clip. A picture may also be a
// file from disk or a library picture, kept in the project and chosen by its `ref:` id
// (shared/kept_sources.tsx); it has no prompt, so its clip is written from a base typed here or
// from what the describe pipeline reads off it.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { IconImage, IconPlus, IconX } from "../ui/icons.js";
import { KINDS, PipelineIcon, isPicture, kindOf } from "../shared/pipeline_kind.js";
import type { PipelineKind } from "../shared/pipeline_kind.js";
import * as api from "../lib/api.js";
import { imageFilesOf, useAnswer, useFileDrop } from "../lib/hooks.js";
import { SourcePicture, isKeptId, keptPicture, keptWord } from "../shared/kept_sources.js";
import type { KeptPicture } from "../shared/kept_sources.js";
import { indexById } from "../lib/collections.js";
import { TextArea } from "../ui/fields.js";
import { t, tw } from "../lib/i18n.js";

export { TARGET_FOR_KIND } from "../shared/pipeline_kind.js";

type Workflow = Schema<"Workflow">;
type Render = Schema<"Render">;
export type ClipSource = Schema<"ClipSource">;
// A picture on the strip: a render, or a picture kept in the project.
type StripPicture = Render | KeptPicture;
// What the step's rows need to be read here: a prompt, its label, and whether it is culled or a clip.
type PromptRowLike = { prompt: string; label?: string; culled?: boolean; source?: ClipSource | null };

export type PipelineShape = { preset: Workflow | null; kind: PipelineKind | null; fromPictures: boolean; needsPicture: boolean };

// The chosen pipeline's preset (kind, and the source pictures it `needs`), looked up again when
// the choice changes. `fromPictures` is a video pipeline that starts from a picture.
export function usePipelineShape(pipeline: string | null | undefined): PipelineShape {
  const [preset] = useAnswer(() => (pipeline
    ? api.generate.workflows().then((answer) => answer.workflows.find((w) => w.ref === pipeline || w.name === pipeline) || null)
    : null), [pipeline], { empty: null });
  const kind = preset ? kindOf(preset.type) : null;
  const needsPicture = !!(preset && preset.needs && preset.needs.length);
  return { preset, kind, fromPictures: kind === "video" && needsPicture, needsPicture };
}

// What the pipeline makes, beside the step's title.
export function KindChip({ preset }: { preset: Workflow | null }): JSX.Element | null {
  if (!preset) return null;
  const kind = kindOf(preset.type);
  const what = preset.needs && preset.needs.length ? KINDS[kind].fromPicture : KINDS[kind].makes;
  return <span class={"kind-chip k-" + kind} title={t("the pipeline chosen for this project: {name}", { name: preset.name })}>
    <PipelineIcon type={kind} size="sm" /><b>{tw(KINDS[kind].name)}</b> · {what}
    <span class="kind-chip-name">{preset.name.replace(/\.json$/, "")}</span></span>;
}

// A picture pasted while nothing that takes text has the focus; a picker's own paste comes first.
function usePastedPictures(onFiles: (files: File[]) => void, disabled: boolean): void {
  useEffect(() => {
    if (disabled) return undefined;
    const handlePaste = (event: ClipboardEvent) => {
      const target = event.target as Element | null; // a paste lands on an element (or the document)
      if (event.defaultPrevented || (target && target.closest && target.closest("input, textarea, [contenteditable]"))) return;
      const files = imageFilesOf(event);
      if (!files.length) return;
      event.preventDefault();
      onFiles(files);
    };
    document.addEventListener("paste", handlePaste);
    return () => document.removeEventListener("paste", handlePaste);
  });
}

const promptOf = (picture: StripPicture): string => ("prompt" in picture ? picture.prompt : "") || "";

type BaseEditorProps = {
  picture: StripPicture;
  index: number;
  base: string | null | undefined;
  disabled: boolean;
  onBase: (id: string, text: string | null) => void;
};

// A picture's base prompt, opened: the text its clip is written from, and reset.
function BaseEditor({ picture, index, base, disabled, onBase }: BaseEditorProps): JSX.Element {
  const own = promptOf(picture);
  const isEdited = base != null;
  return <div class="clip-base">
    <TextArea bare label={t("base prompt for picture {n}", { n: index + 1 })} disabled={disabled}
      value={base ?? own}
      placeholder={own ? "" : t("no prompt; the picture is described first, or write what it shows")}
      onInput={(event) => onBase(picture.id, event.currentTarget.value === own ? null : event.currentTarget.value)} />
    <div class="clip-base-head">
      <span class="grow">{isEdited
        ? <><span class="clip-base-edited">{t("edited")}</span> · {t("the clip is written from this, the picture stays as it is")}</>
        : t("the clip prompt is written from this; edit it to drop what fits a still, or add what the clip should keep")}</span>
      {isEdited && <button type="button" class="btn text small" disabled={disabled}
        onClick={() => onBase(picture.id, null)}>{t("reset")}</button>}
    </div>
  </div>;
}

type ClipPictureProps = Omit<BaseEditorProps, "base"> & {
  bases: Record<string, string>;
  isOpen: boolean;
  onToggle: () => void;
  onRemove: (id: string) => void;
};

// One chosen picture on the strip: its number, remove, its caption and its base prompt.
function ClipPicture({ picture, index, bases, disabled, isOpen, onToggle, onRemove, onBase }: ClipPictureProps): JSX.Element {
  const own = promptOf(picture);
  const caption = "kept" in picture && picture.kept ? `${keptWord(picture)} · ${picture.label}` : own || t("no prompt; described first");
  return <li class={"clip-pic" + (isOpen ? " open" : "")}>
    <SourcePicture image={picture} w={200} lazy={true} />
    <span class="clip-n">{index + 1}</span>
    <button type="button" class="clip-drop" title={t("remove this picture from the list")} aria-label={t("remove picture {n}", { n: index + 1 })}
      disabled={disabled} onClick={() => onRemove(picture.id)}><IconX size="xs" /></button>
    <span class="clip-cap" title={"kept" in picture && picture.kept ? picture.label : own}>{caption}</span>
    <button type="button" class="btn text small" aria-expanded={isOpen} onClick={onToggle}>
      {isOpen ? t("hide base prompt") : bases[picture.id] != null ? t("base prompt · edited") : t("base prompt")}</button>
    {isOpen && <BaseEditor picture={picture} index={index} base={bases[picture.id]} disabled={disabled} onBase={onBase} />}
  </li>;
}

type ClipPanelProps = {
  images: ReadonlyArray<Render>;
  chosen: ReadonlyArray<string>;
  note: string;
  onNote: (note: string) => void;
  onChoose: () => void;
  onRemove: (id: string) => void;
  disabled: boolean;
  bases?: Record<string, string>;
  onBase?: (id: string, text: string | null) => void;
  kept?: Record<string, KeptPicture>;
  onFiles?: (files: File[]) => void;
};

// The pictures chosen to write clip prompts from, with what moves in them. Each picture's own
// prompt is the base its clip prompt is written from; `bases` holds the ones edited here
// ({render id: text}), and `onBase(id, text)` changes one (null puts the picture's own back).
// `kept` is this page's kept pictures; `onFiles(files)` adds files dropped on the strip or pasted.
export function ClipPanel({
  images, chosen, note, onNote, onChoose, onRemove, disabled, bases = {}, onBase = () => {}, kept = {}, onFiles = () => {},
}: ClipPanelProps): JSX.Element {
  const [open, setOpen] = useState<Record<string, boolean>>({});
  const byId = indexById(images);
  const pictures = chosen.map((id): StripPicture | null => byId.get(id) || kept[id] || (isKeptId(id) ? keptPicture(id) : null))
    .filter((picture): picture is StripPicture => !!picture);
  const [isOver, drop] = useFileDrop(onFiles, disabled);
  usePastedPictures(onFiles, disabled);
  return <section class={"clip-panel source-drop" + (isOver ? " over" : "")} aria-label={t("source pictures")} {...drop}>
    <div class="clip-head">
      <b>{t("source pictures")}</b>
      <span class="hint">{t("each becomes one clip prompt, written from the prompt that made it · drop or paste pictures from disk here")}</span>
    </div>
    <div class="clip-row">
      <ul class="clip-strip" aria-label={t("chosen pictures")}>
        {pictures.map((picture, i) => <ClipPicture key={picture.id} picture={picture} index={i} bases={bases} disabled={disabled}
          isOpen={!!open[picture.id]} onToggle={() => setOpen({ ...open, [picture.id]: !open[picture.id] })}
          onRemove={onRemove} onBase={onBase} />)}
        <li><button type="button" class="clip-add" disabled={disabled} onClick={onChoose}>
          <IconPlus size="lg" /><span>{pictures.length ? t("change pictures…") : t("choose pictures…")}</span></button></li>
      </ul>
      <label class="field clip-note"><span>{t("what moves")} <span class="hint">{t("(optional, for every clip)")}</span></span>
        <TextArea bare label={t("what moves")} value={note} disabled={disabled} onInput={(event) => onNote(event.currentTarget.value)}
          placeholder={t("she turns toward the camera, cloak sways in the wind; slow push-in; soft footsteps")} /></label>
    </div>
  </section>;
}

// Where a row's picture came from, in words.
function sourceTag(source: ClipSource, rows: ReadonlyArray<PromptRowLike>): string {
  if (isKeptId(source.render_id)) return source.label ? t("from {name}", { name: source.label }) : t("from a kept picture");
  const from = rows.find((row) => !row.source && row.prompt === source.prompt);
  return from ? t("from {name}'s picture", { name: from.label }) : t("from a picture");
}

type RowSourceProps = {
  source: ClipSource;
  rows: ReadonlyArray<PromptRowLike>;
  used: boolean;
  pipelineName?: string | null;
  disabled: boolean;
  onChange: () => void;
};

// The picture a clip prompt starts from, on its row. `used` is false when the chosen pipeline
// does not start from a picture, so the row keeps it but says it is not used.
export function RowSource({ source, rows, used, pipelineName, disabled, onChange }: RowSourceProps): JSX.Element {
  const [isGone, setGone] = useState(false);
  const [isBaseShown, setBaseShown] = useState(false);
  const image = isKeptId(source.render_id)
    ? keptPicture(source.render_id, source.label)
    : { id: source.render_id, prompt: t("the picture this clip starts from") };
  return <div class={"row-source" + (used ? "" : " unused")}>
    {isGone
      ? <span class="row-source-gone">{t("picture no longer held")}</span>
      : <SourcePicture image={image} w={128} onError={() => setGone(true)} />}
    <span class="row-source-tag">{sourceTag(source, rows)}</span>
    {!used && <span class="hint">{pipelineName ? t("not used by {name}", { name: pipelineName }) : t("not used by this pipeline")}</span>}
    {used && <button type="button" class="btn text small" disabled={disabled} onClick={onChange}>
      <IconImage size="sm" /> {t("change picture")}</button>}
    {source.prompt && <button type="button" class="btn text small" aria-expanded={isBaseShown}
      title={t("the text this clip prompt was written from")} onClick={() => setBaseShown(!isBaseShown)}>{isBaseShown ? t("hide base") : t("base")}</button>}
    {isBaseShown && <p class="row-source-base" aria-label={t("written from")}>{source.prompt}</p>}
  </div>;
}

// For "turn them into clip prompts": each kept prompt's picture, starred first, else the newest,
// in the order of the prompts.
export function picturesOf(rows: ReadonlyArray<PromptRowLike>, images: ReadonlyArray<Render>): string[] {
  const out: string[] = [];
  for (const row of rows) {
    if (row.culled || row.source) continue;
    const made = images.filter((image) => image.prompt === row.prompt && isPicture(image));
    const pick = made.filter((image) => image.starred).pop() || made[made.length - 1];
    if (pick && !out.includes(pick.id)) out.push(pick.id);
  }
  return out;
}
