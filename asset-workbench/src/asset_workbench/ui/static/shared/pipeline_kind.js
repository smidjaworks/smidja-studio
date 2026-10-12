"use strict";

// What kind of thing a ComfyUI pipeline makes -- image, video, audio or text -- in the
// words, icon and colour every screen uses for it. The server reads the kind off the
// workflow's output nodes (`type`, with `because` naming the node that decided it) or
// takes the one set by hand; this module only says it.

import { html } from "../lib/html.js";
import { IconAudio, IconFilm, IconImage, IconText } from "../ui/icons.js";

export const KINDS = {
  image: { icon: IconImage, makes: "a picture per prompt", fromPicture: "a picture from a source image", unit: "picture" },
  video: { icon: IconFilm, makes: "a clip per prompt", fromPicture: "a clip from a source image", unit: "clip" },
  audio: { icon: IconAudio, makes: "a track per prompt", fromPicture: "a track from a source image", unit: "track" },
  text: { icon: IconText, makes: "reads a picture, answers in words", fromPicture: "reads a picture, answers in words", unit: "answer" },
};

// An unknown kind (an older server, a typo in a hand-set one) is drawn as an image, the common case.
export const kindOf = (type) => (KINDS[type] ? type : "image");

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

export function PipelineIcon({ type, size = 16 }) {
  const Icon = KINDS[kindOf(type)].icon;
  return html`<${Icon} size=${size} />`;
}

// The kind as a small coloured tag; the colour comes from style.css's --kind-* tokens.
export function KindTag({ type, title }) {
  const kind = kindOf(type);
  return html`<span class=${"kind-tag k-" + kind} title=${title}><${PipelineIcon} type=${kind} size=${11} />${kind}</span>`;
}

const KEPT = { project: "this project", global: "global", starter: "bundled starter" };

// An option for a list of describe pipelines (the describe dialog, the refine panel, the
// likeness check): its second line says what it does and where it is kept.
export const describeOption = (wf) => ({
  value: wf.ref, label: wf.name,
  detail: `${kindOf(wf.type)} · ${KINDS[kindOf(wf.type)].makes} · ${KEPT[wf.scope] || wf.scope}`,
});
