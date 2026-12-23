// What kind of thing a ComfyUI pipeline makes -- image, video, audio or text -- in the
// words, icon and colour every screen uses for it. The server reads the kind off the
// workflow's output nodes (`type`, with `because` naming the node that decided it) or
// takes the one set by hand; this module only says it. A render says what it is the
// same way (`media`: image, video or audio), so its badge and its viewer come from here.

import type { ComponentType, JSX } from "preact";
import { IconAudio, IconFilm, IconImage, IconText } from "../ui/icons.js";
import type { IconProps, IconSize } from "../ui/icons.js";
import { t, tn, tw, w } from "../lib/i18n.js";
import { ofLibrary } from "../lib/media.js";

export type PipelineKind = "image" | "video" | "audio" | "text";

// `name`, `one` and `unit` are marked words, drawn with tw(); `makes` and `fromPicture` are said already.
type KindWords = { icon: ComponentType<IconProps>; name: string; one: string; makes: string; fromPicture: string; unit: string };

export const KINDS: Record<PipelineKind, KindWords> = {
  image: { icon: IconImage, name: w("image"), one: w("an image pipeline"), makes: t("a picture per prompt"), fromPicture: t("a picture from a source image"), unit: w("picture") },
  video: { icon: IconFilm, name: w("video"), one: w("a video pipeline"), makes: t("a clip per prompt"), fromPicture: t("a clip from a source image"), unit: w("clip") },
  audio: { icon: IconAudio, name: w("audio"), one: w("an audio pipeline"), makes: t("a track per prompt"), fromPicture: t("a track from a source image"), unit: w("track") },
  text: { icon: IconText, name: w("text"), one: w("a text pipeline"), makes: t("reads a picture, answers in words"), fromPicture: t("reads a picture, answers in words"), unit: w("answer") },
};

// What a kind makes, in the page's language: one ("image"), many ("images"), a count ("3 images",
// with the language's own plural) and the knob that sets how many a prompt makes.
export type Unit = { one: string; many: string; count: (n: number) => string; perPrompt: string };
export const UNITS: Record<PipelineKind, Unit> = {
  image: { one: t("image"), many: t("images"), count: (n) => tn(n, "{n} image", "{n} images"), perPrompt: t("images per prompt") },
  video: { one: t("clip"), many: t("clips"), count: (n) => tn(n, "{n} clip", "{n} clips"), perPrompt: t("clips per prompt") },
  audio: { one: t("track"), many: t("tracks"), count: (n) => tn(n, "{n} track", "{n} tracks"), perPrompt: t("tracks per prompt") },
  text: { one: t("answer"), many: t("answers"), count: (n) => tn(n, "{n} answer", "{n} answers"), perPrompt: t("answers per prompt") },
};
export const unitOf = (type: string | null | undefined, count: number): string => (count === 1 ? UNITS[kindOf(type)].one : UNITS[kindOf(type)].many);

// Whatever says what it is: a render's `media`, or a library entry's `kind`.
export type MediaCarrier = { media?: string | null; kind?: string | null };

// What a render or a library entry is: its own `media`, or a library entry's kind (lib/media.ts).
export const mediaOf = (item: MediaCarrier | null | undefined): string =>
  (item && (item.media || ofLibrary(item.kind)?.id)) || "image";
export const isPicture = (item: MediaCarrier | null | undefined): boolean => mediaOf(item) === "image";
// One picture a pipeline can load: not a clip or a track, nor an animation (a sheet is fine to describe).
export const isPictureItem = (item: MediaCarrier & { kind?: string | null }): boolean => isPicture(item) && item.kind !== "animation";

// A clip's or a track's mark on its thumbnail; a picture needs none.
export function MediaBadge({ item }: { item: MediaCarrier | null | undefined }): JSX.Element | null {
  const media = mediaOf(item);
  if (media === "image") return null;
  return <span class={"media-badge k-" + media} title={media === "video" ? t("a video clip") : t("an audio track")}>
    <PipelineIcon type={media} size="sm" /></span>;
}

// An unknown kind (an older server, a typo in a hand-set one) is drawn as an image, the common case.
export const kindOf = (type: string | null | undefined): PipelineKind =>
  (type && KINDS[type as PipelineKind] ? type as PipelineKind : "image");


// What these lines read of a pipeline: its kind, what it needs, why the server said so.
export type PipelineFacts = {
  type?: string | null;
  needs?: ReadonlyArray<unknown> | null;
  set_by_hand?: boolean | null;
  guessed?: string | null;
  because?: string | null;
};

// One line for what a preset makes: the source picture it starts from is part of it.
export const makesLine = (pipeline: PipelineFacts): string => {
  const kind = KINDS[kindOf(pipeline.type)];
  return pipeline.needs && pipeline.needs.length ? kind.fromPicture : kind.makes;
};

// Why the server called it what it did, as a sentence fragment after "because it".
export function becauseLine(pipeline: PipelineFacts): string {
  if (pipeline.set_by_hand) return t("was set by hand; the graph looks like {kind}", { kind: kindName(pipeline.guessed) });
  if (!pipeline.because) return t("has no node that saves video or audio");
  return kindOf(pipeline.type) === "text" ? t("reads with {node} and saves no file", { node: pipeline.because })
    : t("saves with {node}", { node: pipeline.because });
}

// A kind's name in the page's language: "image", "video", "audio", "text".
export function kindName(type: string | null | undefined): string {
  return tw(KINDS[kindOf(type)].name);
}

type PipelineIconProps = { type: string | null | undefined; size?: IconSize };

export function PipelineIcon({ type, size = "lg" }: PipelineIconProps): JSX.Element {
  const Icon = KINDS[kindOf(type)].icon;
  return <Icon size={size} />;
}

type KindTagProps = { type: string | null | undefined; title?: string };

// The kind as a small coloured tag; the colour comes from style.css's --kind-* tokens.
export function KindTag({ type, title }: KindTagProps): JSX.Element {
  const kind = kindOf(type);
  return <span class={"kind-tag k-" + kind} title={title}><PipelineIcon type={kind} size="xs" />{kindName(kind)}</span>;
}

const KEPT: Record<string, string> = { project: w("this game"), global: w("global"), starter: w("bundled starter") };

// A describe pipeline as its option reads it.
export type DescribePipeline = { ref: string; name: string; type?: string | null; scope: string };

// An option for a list of describe pipelines (the describe dialog, the refine panel, the
// likeness check): its second line says what it does and where it is kept.
export const describeOption = (pipeline: DescribePipeline) => ({
  value: pipeline.ref, label: pipeline.name,
  detail: `${kindName(pipeline.type)} · ${KINDS[kindOf(pipeline.type)].makes} · ${tw(KEPT[pipeline.scope] || pipeline.scope)}`,
});
