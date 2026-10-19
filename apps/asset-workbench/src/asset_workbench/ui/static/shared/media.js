"use strict";

// A render shown at size: a picture, a clip that plays, or a track with its player.
// The lightbox and the compare view both draw one; `className` is the picture's and the
// clip's own class (their sizing differs), `src` the full-size file.

import { html } from "../lib/html.js";
import { PipelineIcon, mediaOf } from "./pipeline_kind.js";

export function Media({ item, src, className }) {
  const media = mediaOf(item);
  if (media === "video")
    return html`<video key=${src} class=${className} src=${src} controls loop preload="metadata"
      aria-label=${item.prompt || "a video clip"}></video>`;
  if (media === "audio")
    return html`<div class="lbx-audio k-audio">
      <span class="lbx-audio-icon"><${PipelineIcon} type="audio" size=${48} /></span>
      <audio key=${src} src=${src} controls preload="metadata" aria-label=${item.prompt || "an audio track"}></audio>
    </div>`;
  return html`<img class=${className} src=${src} alt=${item.prompt || ""} />`;
}
