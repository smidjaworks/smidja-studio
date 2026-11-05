// A render shown at size: a picture, a clip that plays, or a track with its player.
// The lightbox and the compare view both draw one; `className` is the picture's and the
// clip's own class (their sizing differs), `src` the full-size file. `song` (the lightbox)
// shows a track's caption and lyrics under its player, and a clip in its own player
// (shared/clip_player.tsx) with `clip` = {onBuild, onSaved, onError}.

import type { JSX } from "preact";
import { mediaOf } from "./pipeline_kind.js";
import type { MediaCarrier } from "./pipeline_kind.js";
import { TrackPlayer, TrackStage } from "./track_player.js";
import type { TrackItem } from "./track_player.js";
import { ClipStage } from "./clip_player.js";
import type { ClipItem } from "./clip_player.js";
import { t } from "../lib/i18n.js";

export type MediaItem = MediaCarrier & ClipItem & TrackItem;
// What a clip's own player hears: a range built, a frame kept, a failure.
export type ClipHandlers = Omit<Parameters<typeof ClipStage>[0], "item" | "src">;

type MediaProps = {
  item: MediaItem;
  src: string;
  className?: string;
  song?: boolean;
  clip?: ClipHandlers | null;
};

export function Media({ item, src, className, song = false, clip = null }: MediaProps): JSX.Element {
  const media = mediaOf(item);
  if (media === "video" && clip)
    return <ClipStage key={src} item={item} src={src} {...clip} />;
  if (media === "video")
    return <video key={src} class={className} src={src} controls loop preload="metadata"
      aria-label={item.prompt || t("a video clip")}></video>;
  if (media === "audio")
    return <div class="lbx-audio">
      {song
        ? <TrackStage key={src} item={item} src={src} />
        : <TrackPlayer key={src} src={src} label={item.prompt || t("an audio track")} />}
    </div>;
  return <img class={className} src={src} alt={item.prompt || ""} />;
}
