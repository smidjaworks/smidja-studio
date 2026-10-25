"use strict";

// What kind of thing a ComfyUI pipeline makes -- image, video, audio or text -- in the
// words, icon and colour every screen uses for it. The server reads the kind off the
// workflow's output nodes (`type`, with `because` naming the node that decided it) or
// takes the one set by hand; this module only says it. A render says what it is the
// same way (`media`: image, video or audio), so its badge and its viewer come from here.

import { html } from "../lib/html.js";
import { IconAudio, IconFilm, IconImage, IconText } from "../ui/icons.js";

export const KINDS = {
  image: { icon: IconImage, makes: "a picture per prompt", fromPicture: "a picture from a source image", unit: "picture" },
  video: { icon: IconFilm, makes: "a clip per prompt", fromPicture: "a clip from a source image", unit: "clip" },
  audio: { icon: IconAudio, makes: "a track per prompt", fromPicture: "a track from a source image", unit: "track" },
  text: { icon: IconText, makes: "reads a picture, answers in words", fromPicture: "reads a picture, answers in words", unit: "answer" },
};

// The word for one and for many of what a kind makes, for counts and buttons.
export const UNITS = {
  image: ["image", "images"], video: ["clip", "clips"], audio: ["track", "tracks"], text: ["answer", "answers"],
};
export const unitOf = (type, n) => UNITS[kindOf(type)][n === 1 ? 0 : 1];

// What a render or a library entry is: its own `media`, or a library entry's kind.
const MEDIA_OF_KIND = { clip: "video", track: "audio" };
export const mediaOf = (item) => (item && (item.media || MEDIA_OF_KIND[item.kind])) || "image";
export const isPicture = (item) => mediaOf(item) === "image";

// A clip's or a track's mark on its thumbnail; a picture needs none.
export function MediaBadge({ item }) {
  const media = mediaOf(item);
  if (media === "image") return null;
  return html`<span class=${"media-badge k-" + media} title=${media === "video" ? "a video clip" : "an audio track"}>
    <${PipelineIcon} type=${media} size="sm" /></span>`;
}

// An unknown kind (an older server, a typo in a hand-set one) is drawn as an image, the common case.
export const kindOf = (type) => (KINDS[type] ? type : "image");

// The target model a kind of pipeline is written for, until the person picks another.
export const TARGET_FOR_KIND = { image: "qwen", video: "h3", audio: "music" };

// One line for what a preset makes: the source picture it starts from is part of it.
export const makesLine = (wf) => {
  const kind = KINDS[kindOf(wf.type)];
  return wf.needs && wf.needs.length ? kind.fromPicture : kind.makes;
};

// Why the server called it what it did, as a sentence fragment after "because it".
export function becauseLine(wf) {
  if (wf.set_by_hand) return `was set by hand; the graph looks like ${wf.guessed}`;
  if (!wf.because) return "has no node that saves video or audio";
  return kindOf(wf.type) === "text" ? `reads with ${wf.because} and saves no file` : `saves with ${wf.because}`;
}

export function PipelineIcon({ type, size = "lg" }) {
  const Icon = KINDS[kindOf(type)].icon;
  return html`<${Icon} size=${size} />`;
}

// The kind as a small coloured tag; the colour comes from style.css's --kind-* tokens.
export function KindTag({ type, title }) {
  const kind = kindOf(type);
  return html`<span class=${"kind-tag k-" + kind} title=${title}><${PipelineIcon} type=${kind} size="xs" />${kind}</span>`;
}

const KEPT = { project: "this project", global: "global", starter: "bundled starter" };

// An option for a list of describe pipelines (the describe dialog, the refine panel, the
// likeness check): its second line says what it does and where it is kept.
export const describeOption = (wf) => ({
  value: wf.ref, label: wf.name,
  detail: `${kindOf(wf.type)} · ${KINDS[kindOf(wf.type)].makes} · ${KEPT[wf.scope] || wf.scope}`,
});
