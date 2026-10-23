"use strict";

// A render shown at size: a picture, a clip that plays, or a track with its player.
// The lightbox and the compare view both draw one; `className` is the picture's and the
// clip's own class (their sizing differs), `src` the full-size file. `song` (the lightbox)
// shows a track's caption and lyrics under its player, and a clip in its own player
// (shared/clip_player.js) with `clip` = {onBuild, onSaved, onError}.

import { html } from "../lib/html.js";
import { mediaOf } from "./pipeline_kind.js";
import { TrackPlayer, TrackStage } from "./track_player.js";
import { ClipStage } from "./clip_player.js";

export function Media({ item, src, className, song = false, clip = null }) {
  const media = mediaOf(item);
  if (media === "video" && clip)
    return html`<${ClipStage} key=${src} item=${item} src=${src} ...${clip} />`;
  if (media === "video")
    return html`<video key=${src} class=${className} src=${src} controls loop preload="metadata"
      aria-label=${item.prompt || "a video clip"}></video>`;
  if (media === "audio")
    return html`<div class="lbx-audio">
      ${song
        ? html`<${TrackStage} key=${src} item=${item} src=${src} />`
        : html`<${TrackPlayer} key=${src} src=${src} label=${item.prompt || "an audio track"} />`}
    </div>`;
  return html`<img class=${className} src=${src} alt=${item.prompt || ""} />`;
}
