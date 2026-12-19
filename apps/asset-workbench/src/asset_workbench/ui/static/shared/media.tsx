// A render shown at size: a picture, a clip that plays, or a track with its player.
// The lightbox and the compare view both draw one; `className` is the picture's and the
// clip's own class (their sizing differs), `src` the full-size file. `song` (the lightbox)
// shows a track's caption and lyrics under its player, and a clip in its own player
// (shared/clip_player.tsx) with `clip` = {onBuild, onSaved, onError}, which plays as it opens.
// Elsewhere (compare, review, assign) a clip waits for its play: two to four columns would only
// talk over each other. Every clip and track here is one of lib/now_playing.ts's.

import type { JSX } from "preact";
import { useEffect, useRef } from "../vendor/hooks.module.js";
import { useNowPlaying } from "../lib/now_playing.js";
import { gainOf, sound } from "../lib/sound.js";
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

// A clip in the browser's own player, heard one thing at a time, starting at every player's volume
// (lib/sound.ts); its own controls change it for this clip alone.
function PlainClip({ src, className, label }: { src: string; className?: string; label: string }): JSX.Element {
  const video = useRef<HTMLVideoElement | null>(null);
  useNowPlaying(video);
  useEffect(() => {
    const { volume, muted } = sound();
    if (video.current) Object.assign(video.current, { volume: gainOf(volume), muted });
  }, []);
  return <video ref={video} class={className} src={src} controls loop preload="metadata" aria-label={label}></video>;
}

export function Media({ item, src, className, song = false, clip = null }: MediaProps): JSX.Element {
  const media = mediaOf(item);
  if (media === "video" && clip)
    return <ClipStage key={src} item={item} src={src} {...clip} />;
  if (media === "video")
    return <PlainClip key={src} src={src} className={className} label={item.prompt || t("a video clip")} />;
  if (media === "audio")
    return <div class="lbx-audio">
      {song
        ? <TrackStage key={src} item={item} src={src} />
        : <TrackPlayer key={src} src={src} label={item.prompt || t("an audio track")} />}
    </div>;
  return <img class={className} src={src} alt={item.prompt || ""} />;
}
