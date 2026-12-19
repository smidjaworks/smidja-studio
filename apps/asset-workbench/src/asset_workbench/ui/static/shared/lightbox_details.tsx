// The lightbox's details tab (lightbox.tsx): what the picture can become (make_block.tsx), the
// file, the marks (tags and keep), the prompt and negative prompt, and the parameters a render was
// made with; and the "more like this" tab.
// A section with nothing to say is left out rather than shown empty.

import type { JSX, RefObject } from "preact";
import { t, tw, w } from "../lib/i18n.js";
import { copyText } from "../lib/download.js";
import { bytesText, dayText, sizeText } from "../lib/format.js";
import { IconCheck, IconCopy, IconDice } from "../ui/icons.js";
import { Facts, type Fact } from "../ui/facts.js";
import { ClampText } from "../ui/clamp_text.js";
import { mediaOf } from "./pipeline_kind.js";
import { TagEditor } from "./tag_editor.js";
import type { SuggestTarget } from "./tag_editor.js";
import { tagsOf } from "./filter_bar.js";
import { MakeBlock } from "./make_block.js";
import type { MakeOffer } from "./make_block.js";

// What a render was made with; the size of a library sheet or animation is on the entry instead.
type RenderParams = {
  width?: number | null;
  height?: number | null;
  negative?: string | null;
  render_seconds?: number | null;
  // What it was asked with; `written` is the prompt its pipeline wrote from the words first.
  made_with?: { written?: string } | null;
  [key: string]: unknown;
};

// A picture, clip or track the viewer shows.
export type LightboxItem = {
  id: string;
  src: string;
  fullSrc?: string;
  prompt?: string;
  seed?: number | null;
  params?: RenderParams | null;
  starred?: boolean;
  tags?: string[];
  width?: number | null;
  height?: number | null;
  file_size?: number | null;
  kind?: string;
  // When it was made: a moment, or the server's date text (dayText reads both).
  created?: string | number | null;
  file?: string;
  // A file from the person's disk, not a render.
  imported?: boolean;
};

// A change of an item's marks: its star, tags added or removed.
export type MarkChange = { starred?: boolean; add_tags?: string[]; remove_tags?: string[] };
// A picture describe looks at for tag suggestions.
export type { SuggestTarget };

// [key in params, label shown]; a value the render did not record reads "not recorded". The
// size and the file's size are the file section's.
const FIELDS: [string, string][] = [
  ["seed", w("seed")],
  ["steps", w("steps")],
  ["cfg", "cfg"],
  ["sampler", w("sampler")],
  ["scheduler", w("scheduler")],
  ["denoise", w("denoise")],
  ["render_seconds", w("render time")],
  ["workflow", w("workflow")],
];
const TRACK_FIELDS = FIELDS.filter(([key]) => ["seed", "steps", "cfg", "render_seconds", "workflow"].includes(key));

function paramText(item: LightboxItem, key: string): unknown {
  const params = item.params || {};
  if (key === "seed") return item.seed;
  if (key === "render_seconds") return params.render_seconds == null ? null : `${params.render_seconds} s`;
  return params[key];
}

// The file: its size in pixels and on disk, what it is, and when it was made or kept, or for a
// file from the person's disk that it came from there and when.
function fileFactsOf(item: LightboxItem): Fact[] {
  const params = item.params;
  return [
    [t("size"), sizeText(params?.width, params?.height) || sizeText(item.width, item.height) || null, { mono: true }],
    [t("file size"), item.file_size == null ? null : bytesText(item.file_size), { mono: true }],
    [t("kind"), item.kind || mediaOf(item) || null],
    item.imported
      ? [t("from disk"), item.created == null ? null : t("imported {date}", { date: dayText(item.created, { year: true }) }), { mono: true }]
      : [t("saved"), item.created == null ? null : dayText(item.created, { year: true }), { mono: true }],
  ];
}

type Again = { why: string | null; open: () => void };
type TextBlockProps = { label: string; text: string; onCopy: (text: string) => void; again?: Again | null };

function TextBlock({ label, text, onCopy, again = null }: TextBlockProps): JSX.Element {
  return (
    <section class="lbx-block">
      <div class="lbx-block-head">
        <span class="lbx-label">{label}</span>
        <span class="grow"></span>
        {text && <button class="btn tonal small" onClick={() => onCopy(text)}>
          <IconCopy size="sm" /> {t("copy")}</button>}
      </div>
      {text ? <ClampText className="lbx-text" text={text} lines={6} /> : <p class="lbx-text none">{t("not recorded")}</p>}
      {again && <button type="button" class="btn tonal small" disabled={!!again.why} title={again.why || ""} onClick={again.open}>
        <IconDice size="sm" /> {t("again, new seed")}</button>}
    </section>
  );
}

function FileBlock({ item }: { item: LightboxItem }): JSX.Element | null {
  const facts = fileFactsOf(item).filter(([, value]) => value != null);
  if (facts.length === 0) return null;
  return (
    <section class="lbx-block lbx-file" aria-label={t("file")}>
      <div class="lbx-label">{t("file")}</div>
      <Facts columns={2} items={facts} label={t("file")} />
    </section>
  );
}

function ParamsBlock({ item, isTrack }: { item: LightboxItem; isTrack: boolean }): JSX.Element {
  const facts = (isTrack ? TRACK_FIELDS : FIELDS).map(([key, label]): Fact => {
    const value = paramText(item, key);
    return [tw(label), value == null ? null : String(value), { mono: true, wide: key === "workflow" }];
  });
  return (
    <section class="lbx-block">
      <div class="lbx-label">{t("parameters")}</div>
      <Facts className="lbx-params" none={t("not recorded")} items={facts} />
      {!item.params && <p class="hint">{t("this image has no recorded parameters; only the prompt and seed were kept.")}</p>}
    </section>
  );
}

type KeepButtonProps = { isKept: boolean; onKeep: () => void };

export function KeepButton({ isKept, onKeep }: KeepButtonProps): JSX.Element {
  return (
    <button class={"btn " + (isKept ? "tonal on" : "filled")} onClick={onKeep}>
      {isKept ? <><IconCheck size="sm" /> {t("kept")}</> : t("keep")}</button>
  );
}

export type DetailsTabProps = {
  item: LightboxItem;
  shown: Set<string>;
  tagInput: RefObject<HTMLInputElement | null>;
  knownTags: string[];
  suggestOf: ((item: LightboxItem) => SuggestTarget) | null;
  isKept?: boolean;
  onKeep?: ((item: LightboxItem) => void) | null;
  onMark?: ((item: LightboxItem, change: MarkChange) => void) | null;
  // What the item can become, and what runs before one is started (the viewer closes).
  make?: MakeOffer | null;
  onMakePicked?: (() => void) | null;
  // One more of it, asked as it was, under its prompt.
  again?: Again | null;
};

// Tags and keep, for a viewer that can mark.
function MarksRow({ item, shown, tagInput, knownTags, suggestOf, isKept = false, onKeep, onMark }: DetailsTabProps & { onMark: NonNullable<DetailsTabProps["onMark"]> }): JSX.Element {
  return (
    <div class="lbx-marks">
      {shown.has("tags") && <TagEditor key={item.id} tags={tagsOf(item)} suggestions={knownTags} inputRef={tagInput}
        suggest={suggestOf && mediaOf(item) === "image" ? suggestOf(item) : null}
        onAdd={(tag) => onMark(item, { add_tags: [tag] })}
        onAddAll={(list) => onMark(item, { add_tags: list })}
        onRemove={(tag) => onMark(item, { remove_tags: [tag] })} />}
      {onKeep && <KeepButton isKept={isKept} onKeep={() => onKeep(item)} />}
    </div>
  );
}

// The words that made it; with a prompt the pipeline wrote from them first, both.
function PromptBlocks({ item, again }: { item: LightboxItem; again?: Again | null }): JSX.Element | null {
  const written = item.params?.made_with?.written;
  if (!item.prompt) return null;
  return (
    <>
      <TextBlock label={written ? t("you asked") : t("prompt")} text={item.prompt} onCopy={copyText} again={again} />
      {written && <TextBlock label={t("the prompt written from it")} text={written} onCopy={copyText} />}
    </>
  );
}

export function DetailsTab(props: DetailsTabProps): JSX.Element {
  const { item, shown, onMark, make } = props;
  // A track has no negative prompt or size; its caption and lyrics are on the stage, under its player.
  const isTrack = mediaOf(item) === "audio";
  const negative = item.params && item.params.negative;
  return (
    <>
      {shown.has("make") && make && <MakeBlock {...make} onPicked={props.onMakePicked} />}
      {shown.has("file") && <FileBlock item={item} />}
      {onMark && <MarksRow {...props} onMark={onMark} />}
      {!isTrack && shown.has("prompt") && <PromptBlocks item={item} again={props.again} />}
      {!isTrack && shown.has("negative") && negative && <TextBlock label={t("negative prompt")} text={negative} onCopy={copyText} />}
      {shown.has("parameters") && <ParamsBlock item={item} isTrack={isTrack} />}
    </>
  );
}

// Where "more like this" puts the row: the pipeline that made it, and the tab it lands in.
export type MoreTo = { pipeline: string; tab: string };
type MoreCardProps = { item: LightboxItem; to: MoreTo | null; onMore: (item: LightboxItem) => void; buttonRef: RefObject<HTMLButtonElement | null> };

// The button that hands this asset's prompt to the prompts step of the pipeline that made it, and
// where it goes (TODO canvas 2026-12-19, 11c). `onMore(item)` opens it; the render is launched from there.
export function MoreCard({ item, to, onMore, buttonRef }: MoreCardProps): JSX.Element {
  return (
    <section class="lbx-block lbx-more">
      <p class="hint">{t("opens the prompts step of the pipeline that made this, with this prompt added; you launch it from there")}</p>
      {to && <section class="lbx-block lbx-more-to">
        <div class="lbx-label">{t("goes to")}</div>
        <Facts items={[[t("pipeline"), to.pipeline], [t("tab"), to.tab]]} />
        <p class="hint">{t("the picture goes along as the row's source only when that pipeline takes one; a pipeline no longer in the game falls back to an open tab of the same kind")}</p>
      </section>}
      <button type="button" ref={buttonRef} class="btn filled" onClick={() => onMore(item)}>
        {t("add to prompts →")}</button>
    </section>
  );
}
