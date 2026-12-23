// A small picture of a render, a library file or a frame set, where only the picture is wanted:
// a strip of takes, a picker's tile, a link's preview, a step of an item's history. `item` is the
// picture as `{kind, id}` (or a catalog link's `{kind, ref, project}`), and its source (sources.ts)
// says where the thumbnail is; `src` instead shows a picture that has its own url (a data url, a
// lineage node's thumb; "" when it has none). A picture that fails to load shows `fallback` (the first letter of what
// it is) instead of a broken image. A track (its `media`, as the source names it: a render's
// "audio", a library entry's "track") is its waveform in the theme's colours (TrackWave). Cards with actions are ImageTile; a picture at size is Media.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { classes } from "../lib/format.js";
import { isTrack, sourceOf } from "./sources.js";
import type { PictureRef } from "./sources.js";
import { TrackWave } from "./track_player.js";

// `media` is optional; a track's is what draws it as a waveform.
export const renderRef = (id: string, media?: string | null): PictureRef => ({ kind: "render", id, media });
export const libraryRef = (id: string, media?: string | null): PictureRef => ({ kind: "library", id, media });

// A picker's item, as thumbRef reads it.
export type PickerPicture = { from?: string | null; id: string; project?: string | null; kind?: string | null; media?: string | null };

// The `{kind, id}` (or frame set's `{kind, ref, project}`) a picker's item is shown by; its
// source kind is `from`, because a library entry's own `kind` is still, sheet, clip.
// A library entry's media word is its `kind` (still, clip, track).
export const thumbRef = (picture: PickerPicture): PictureRef => (picture.from === "frameset"
  ? { kind: "frameset", ref: picture.id, project: picture.project }
  : { kind: picture.from || "render", id: picture.id, media: picture.from === "library" ? picture.kind : picture.media });

type ThumbProps = {
  item?: PictureRef | null;
  src?: string | null;
  w?: number;
  alt?: string;
  lazy?: boolean;
  className?: string;
  fallback?: string | null;
  title?: string;
  onError?: () => void;
  draggable?: boolean;
};

// `w` is the width asked of the server, `alt` the text for a picture that says something.
// `onError` tells the caller too, for a strip that says its renders are gone. `draggable` false
// keeps a strip a frame is scrubbed along from dragging the picture away.
export function Thumb({ item = null, src = null, w = 160, alt = "", lazy = true, className = "", fallback = null, title, onError, draggable }: ThumbProps): JSX.Element {
  // the url that failed, so a new picture (a revision, the next frame of a loop) is tried again
  const [brokenUrl, setBrokenUrl] = useState("");
  if (src === null && item && isTrack(item)) return <TrackWave src={sourceOf(item).imageUrl(item)}className={className} title={title} />;
  const url = src !== null ? src : item ? sourceOf(item).thumbUrl(item, w) : "";
  if (!url || url === brokenUrl) {
    const letter = fallback !== null ? fallback : item ? sourceOf(item).word(item).slice(0, 1) : "";
    return <span class={classes("thumb-none", className)} aria-hidden="true">{letter}</span>;
  }
  const handleError = () => {
    setBrokenUrl(url);
    if (onError) onError();
  };
  return <img class={className || undefined} src={url} alt={alt} title={title} loading={lazy ? "lazy" : undefined}
    draggable={draggable} onError={handleError} />;
}
