// The lightbox's details tab (lightbox.tsx): what the picture can become (make_block.tsx), then
// folds (viewer_folds.tsx) for the file, its metadata (lightbox_metadata.tsx), the tags, the prompt
// and negative prompt, and the parameters a render was made with; and the "more like this" tab.
// A section with nothing to say is left out rather than shown empty.

import type { JSX, RefObject } from "preact";
import { t, tn, tw, w } from "../lib/i18n.js";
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
import { MAX_TAGS } from "./tag_editor.js";
import { ViewerFold } from "./viewer_folds.js";
import type { ViewerFolds } from "./viewer_folds.js";
import { MetadataBlock, metadataSummary } from "./lightbox_metadata.js";
import type { EditorTarget } from "./lightbox_tools.js";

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
  // A library entry's: the render it was kept from, and the game it was made in.
  render_id?: string | null;
  project?: string | null;
  // The row of the prompts it was rendered from, counted from 0.
  prompt_index?: number | null;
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
type TextBlockProps = { label: string; text: string; onCopy: (text: string) => void };

// One of two texts in the prompt's fold (what was asked, the prompt written from it): its words, a copy.
function TextBlock({ label, text, onCopy }: TextBlockProps): JSX.Element {
  return (
    <section class="lbx-block">
      <div class="lbx-block-head">
        <span class="lbx-label">{label}</span>
        <span class="grow"></span>
        <button class="btn tonal small" onClick={() => onCopy(text)}><IconCopy size="sm" /> {t("copy")}</button>
      </div>
      <ClampText className="lbx-text" text={text} lines={6} />
    </section>
  );
}

// Copy, at a fold's bar, so it works folded.
function CopyIcon({ text, label }: { text: string; label: string }): JSX.Element {
  return <button type="button" class="icon-btn lbx-fold-copy" aria-label={label} title={label}
    onClick={() => copyText(text)}><IconCopy size="sm" /></button>;
}

const fileFacts = (item: LightboxItem): Fact[] => fileFactsOf(item).filter(([, value]) => value != null);

// The file fold's line: its size, file size and kind.
const fileSummary = (item: LightboxItem): string => fileFacts(item).slice(0, 3).map(([, value]) => String(value)).join(" · ");

function ParamsFacts({ item, isTrack }: { item: LightboxItem; isTrack: boolean }): JSX.Element {
  const facts = (isTrack ? TRACK_FIELDS : FIELDS).map(([key, label]): Fact => {
    const value = paramText(item, key);
    return [tw(label), value == null ? null : String(value), { mono: true, wide: key === "workflow" }];
  });
  return (
    <>
      <Facts className="lbx-params" none={t("not recorded")} items={facts} />
      {!item.params && <p class="hint">{t("this image has no recorded parameters; only the prompt and seed were kept.")}</p>}
    </>
  );
}

// The parameters fold's line: the seed, the steps, the sampler and the workflow, those recorded.
function paramsSummary(item: LightboxItem): string {
  const params = item.params || {};
  const steps = typeof params.steps === "number" ? tn(params.steps, "{n} step", "{n} steps") : null;
  const said = [item.seed == null ? null : t("seed {seed}", { seed: item.seed }), steps, params.sampler, params.workflow];
  return said.filter((part) => part != null && part !== "").map(String).join(" · ") || t("not recorded");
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
  // Which folds are open (viewer_folds.tsx), and the file's place for *show in Explorer*.
  folds: ViewerFolds;
  revealTarget?: EditorTarget | null;
};

type MarkProps = DetailsTabProps & { onMark: NonNullable<DetailsTabProps["onMark"]> };

// The tags fold, for a viewer that can mark; its line says the tags.
function TagsFold({ item, folds, tagInput, knownTags, suggestOf, onMark }: MarkProps): JSX.Element {
  const tags = tagsOf(item);
  const summary = (tags.length ? tags.join(", ") : t("none")) + " · " + t("{n} of {max}", { n: tags.length, max: MAX_TAGS });
  return (
    <ViewerFold id="tags" folds={folds} title={t("tags")} summary={summary}>
      <TagEditor key={item.id} tags={tags} suggestions={knownTags} inputRef={tagInput} head={false}
        suggest={suggestOf && mediaOf(item) === "image" ? suggestOf(item) : null}
        onAdd={(tag) => onMark(item, { add_tags: [tag] })}
        onAddAll={(list) => onMark(item, { add_tags: list })}
        onRemove={(tag) => onMark(item, { remove_tags: [tag] })} />
    </ViewerFold>
  );
}

// The words that made it; with a prompt the pipeline wrote from them first, both, each copyable.
function PromptFold({ item, folds }: { item: LightboxItem; folds: ViewerFolds }): JSX.Element | null {
  const written = item.params?.made_with?.written;
  if (!item.prompt) return null;
  return (
    <ViewerFold id="prompt" folds={folds} title={t("prompt")} summary={item.prompt}
      aside={<CopyIcon text={item.prompt} label={written ? t("copy what you asked") : t("copy the prompt")} />}>
      {written ? <>
        <TextBlock label={t("you asked")} text={item.prompt} onCopy={copyText} />
        <TextBlock label={t("the prompt written from it")} text={written} onCopy={copyText} />
      </> : <ClampText className="lbx-text" text={item.prompt} lines={6} />}
    </ViewerFold>
  );
}

// Above the folds, never folded: ask it again with a new seed, and keep it.
function ActionsRow({ item, again, isKept, onKeep }: { item: LightboxItem; again?: Again | null; isKept?: boolean; onKeep?: ((item: LightboxItem) => void) | null }): JSX.Element | null {
  if (!again && !onKeep) return null;
  return (
    <div class="lbx-marks"><span></span>
      {again ? <button type="button" class="btn tonal small" disabled={!!again.why} title={again.why || ""} onClick={again.open}>
        <IconDice size="sm" /> {t("again, new seed")}</button> : null}
      {onKeep && <KeepButton isKept={!!isKept} onKeep={() => onKeep(item)} />}
    </div>
  );
}

// The facts folds: the file, and what the workbench knows it by.
function FileFolds({ item, folds, shown, revealTarget }: Pick<DetailsTabProps, "item" | "folds" | "shown" | "revealTarget">): JSX.Element {
  const facts = fileFacts(item);
  return (
    <>
      {shown.has("file") && facts.length > 0 && <ViewerFold id="file" folds={folds} title={t("file")} summary={fileSummary(item)}>
        <Facts columns={2} items={facts} label={t("file")} />
      </ViewerFold>}
      {shown.has("metadata") && <ViewerFold id="metadata" folds={folds} title={t("metadata")} summary={metadataSummary(item)}>
        <MetadataBlock item={item} target={revealTarget ?? null} />
      </ViewerFold>}
    </>
  );
}

export function DetailsTab(props: DetailsTabProps): JSX.Element {
  const { item, shown, onMark, onKeep, make, folds } = props;
  // A track has no negative prompt or size; its caption and lyrics are on the stage, under its player.
  const isTrack = mediaOf(item) === "audio";
  const negative = item.params && item.params.negative;
  return (
    <>
      {shown.has("make") && make && <MakeBlock {...make} onPicked={props.onMakePicked} />}
      <ActionsRow item={item} again={isTrack ? null : props.again} isKept={props.isKept} onKeep={onMark ? onKeep : null} />
      <div class="lbx-folds">
        <FileFolds {...props} />
        {onMark && shown.has("tags") && <TagsFold {...props} onMark={onMark} />}
        {!isTrack && shown.has("prompt") && <PromptFold item={item} folds={folds} />}
        {!isTrack && shown.has("negative") && negative && <ViewerFold id="negative" folds={folds} title={t("negative prompt")} summary={negative}
          aside={<CopyIcon text={negative} label={t("copy the negative prompt")} />}>
          <ClampText className="lbx-text" text={negative} lines={6} />
        </ViewerFold>}
        {shown.has("parameters") && <ViewerFold id="parameters" folds={folds} title={t("parameters")} summary={paramsSummary(item)}>
          <ParamsFacts item={item} isTrack={isTrack} />
        </ViewerFold>}
      </div>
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
