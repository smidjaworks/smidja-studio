// The lightbox's details tab (lightbox.tsx): the file, the marks (tags and keep), the prompt
// and negative prompt, and the parameters a render was made with; and the "more like this" tab.
// A section with nothing to say is left out rather than shown empty.

import type { JSX, RefObject } from "preact";
import { t } from "../lib/i18n.js";
import { copyText } from "../lib/download.js";
import { bytesText, dayText, sizeText } from "../lib/format.js";
import { IconCheck, IconCopy } from "../ui/icons.js";
import { Facts } from "../ui/facts.js";
import { mediaOf } from "./pipeline_kind.js";
import { TagEditor } from "./tag_editor.js";
import { tagsOf } from "./filter_bar.js";

// What a render was made with; the size of a library sheet or animation is on the entry instead.
type RenderParams = {
  width?: number | null;
  height?: number | null;
  negative?: string | null;
  render_seconds?: number | null;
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
  width?: number;
  height?: number;
  file_size?: number | null;
  kind?: string;
  created?: number | null;
  file?: string;
};

// A change of an item's marks: its star, tags added or removed.
export type MarkChange = { starred?: boolean; add_tags?: string[]; remove_tags?: string[] };
// A picture describe looks at for tag suggestions.
export type SuggestTarget = { render_id?: string; library_id?: string };

// tag_editor.js is not typed yet: what the lightbox passes it.
type TagEditorProps = {
  tags: string[];
  suggestions: string[];
  inputRef: RefObject<HTMLInputElement | null>;
  suggest: SuggestTarget | null;
  onAdd: (tag: string) => void;
  onAddAll: (tags: string[]) => void;
  onRemove: (tag: string) => void;
};
const Tags = TagEditor as unknown as (props: TagEditorProps & { key?: string }) => JSX.Element;

// [key in params, label shown]; a value the render did not record reads "not recorded". The
// size and the file's size are the file section's.
const FIELDS: [string, string][] = [
  ["seed", "seed"],
  ["steps", "steps"],
  ["cfg", "cfg"],
  ["sampler", "sampler"],
  ["scheduler", "scheduler"],
  ["denoise", "denoise"],
  ["render_seconds", "render time"],
  ["workflow", "workflow"],
];
const TRACK_FIELDS = FIELDS.filter(([key]) => ["seed", "steps", "cfg", "render_seconds", "workflow"].includes(key));

function paramText(item: LightboxItem, key: string): unknown {
  const params = item.params || {};
  if (key === "seed") return item.seed;
  if (key === "render_seconds") return params.render_seconds == null ? null : `${params.render_seconds} s`;
  return params[key];
}

type Fact = [string, unknown, { mono?: boolean; wide?: boolean }?];

// The file: its size in pixels and on disk, what it is, when it was made or kept.
function fileFactsOf(item: LightboxItem): Fact[] {
  const params = item.params;
  return [
    [t("size"), sizeText(params?.width, params?.height) || sizeText(item.width, item.height) || null, { mono: true }],
    [t("file size"), item.file_size == null ? null : bytesText(item.file_size), { mono: true }],
    [t("kind"), item.kind || mediaOf(item) || null],
    [t("saved"), item.created == null ? null : dayText(item.created, { year: true }), { mono: true }],
  ];
}

type TextBlockProps = { label: string; text: string; onCopy: (text: string) => void };

function TextBlock({ label, text, onCopy }: TextBlockProps): JSX.Element {
  return (
    <section class="lbx-block">
      <div class="lbx-block-head">
        <span class="lbx-label">{label}</span>
        <span class="grow"></span>
        {text && <button class="btn tonal small" onClick={() => onCopy(text)}>
          <IconCopy size="sm" /> copy</button>}
      </div>
      <p class={"lbx-text" + (text ? "" : " none")}>{text || "not recorded"}</p>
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
  const facts = (isTrack ? TRACK_FIELDS : FIELDS).map(([key, label]) => {
    const value = paramText(item, key);
    return [label, value == null ? null : String(value), { mono: true, wide: key === "workflow" }];
  });
  return (
    <section class="lbx-block">
      <div class="lbx-label">parameters</div>
      <Facts className="lbx-params" none="not recorded" label={undefined} items={facts} />
      {!item.params && <p class="hint">this image has no recorded parameters; only the prompt and seed were kept.</p>}
    </section>
  );
}

type KeepButtonProps = { isKept: boolean; onKeep: () => void };

export function KeepButton({ isKept, onKeep }: KeepButtonProps): JSX.Element {
  return (
    <button class={"btn " + (isKept ? "tonal on" : "filled")} onClick={onKeep}>
      {isKept ? <><IconCheck size="sm" /> kept</> : "keep"}</button>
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
};

// Tags and keep, for a viewer that can mark.
function MarksRow({ item, shown, tagInput, knownTags, suggestOf, isKept = false, onKeep, onMark }: DetailsTabProps & { onMark: NonNullable<DetailsTabProps["onMark"]> }): JSX.Element {
  return (
    <div class="lbx-marks">
      {shown.has("tags") && <Tags key={item.id} tags={tagsOf(item)} suggestions={knownTags} inputRef={tagInput}
        suggest={suggestOf && mediaOf(item) === "image" ? suggestOf(item) : null}
        onAdd={(tag) => onMark(item, { add_tags: [tag] })}
        onAddAll={(list) => onMark(item, { add_tags: list })}
        onRemove={(tag) => onMark(item, { remove_tags: [tag] })} />}
      {onKeep && <KeepButton isKept={isKept} onKeep={() => onKeep(item)} />}
    </div>
  );
}

export function DetailsTab(props: DetailsTabProps): JSX.Element {
  const { item, shown, onMark } = props;
  // A track has no negative prompt or size; its caption and lyrics are on the stage, under its player.
  const isTrack = mediaOf(item) === "audio";
  const negative = item.params && item.params.negative;
  return (
    <>
      {shown.has("file") && <FileBlock item={item} />}
      {onMark && <MarksRow {...props} onMark={onMark} />}
      {!isTrack && shown.has("prompt") && item.prompt && <TextBlock label="prompt" text={item.prompt} onCopy={copyText} />}
      {!isTrack && shown.has("negative") && negative && <TextBlock label="negative prompt" text={negative} onCopy={copyText} />}
      {shown.has("parameters") && <ParamsBlock item={item} isTrack={isTrack} />}
    </>
  );
}

type MoreCardProps = { item: LightboxItem; onMore: (item: LightboxItem) => void; buttonRef: RefObject<HTMLButtonElement | null> };

// The button that hands this image's prompt to the prompts step. `onMore(item)` opens it;
// the render is launched from there.
export function MoreCard({ item, onMore, buttonRef }: MoreCardProps): JSX.Element {
  return (
    <section class="lbx-block lbx-more">
      <p class="hint">opens the prompts step with this prompt added; you launch it from there</p>
      <button type="button" ref={buttonRef} class="btn filled" onClick={() => onMore(item)}>
        add to prompts →</button>
    </section>
  );
}
