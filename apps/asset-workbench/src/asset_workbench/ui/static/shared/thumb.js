"use strict";

// A small picture of a render, a library file or a frame set, where only the picture is wanted:
// a strip of takes, a picker's tile, a link's preview, a step of an item's history. `item` is the
// picture as `{kind, id}` (or a catalog link's `{kind, ref, project}`), and its source (sources.js)
// says where the thumbnail is; `src` instead shows a picture that has its own url (a data url, a
// lineage node's thumb; "" when it has none). A picture that fails to load shows `fallback` (the first letter of what
// it is) instead of a broken image. A track (its `media`, as the source names it: a render's
// "audio", a library entry's "track") is its waveform in the theme's colours (TrackWave). Cards with actions are ImageTile; a picture at size is Media.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { isTrack, sourceOf } from "./sources.js";
import { TrackWave } from "./track_player.js";

// `media` is optional; a track's is what draws it as a waveform.
export const renderRef = (id, media) => ({ kind: "render", id, media });
export const libraryRef = (id, media) => ({ kind: "library", id, media });

// The `{kind, id}` (or frame set's `{kind, ref, project}`) a picker's item is shown by; its
// source kind is `from`, because a library entry's own `kind` is still, sheet, clip.
// A library entry's media word is its `kind` (still, clip, track).
export const thumbRef = (img) => (img.from === "frameset" ? { kind: "frameset", ref: img.id, project: img.project }
  : { kind: img.from || "render", id: img.id, media: img.from === "library" ? img.kind : img.media });

// `w` is the width asked of the server, `alt` the text for a picture that says something.
// `onError` tells the caller too, for a strip that says its renders are gone.
export function Thumb({ item = null, src = null, w = 160, alt = "", lazy = true, className = "", fallback = null, title, onError }) {
  const [broken, setBroken] = useState(false);
  if (src === null && isTrack(item)) return html`<${TrackWave} src=${sourceOf(item).imageUrl(item)} className=${className} title=${title} />`;
  const url = src !== null ? src : item ? sourceOf(item).thumbUrl(item, w) : "";
  if (!url || broken) {
    const letter = fallback !== null ? fallback : item ? sourceOf(item).word(item).slice(0, 1) : "";
    return html`<span class=${"thumb-none" + (className ? " " + className : "")} aria-hidden="true">${letter}</span>`;
  }
  return html`<img class=${className || undefined} src=${url} alt=${alt} title=${title} loading=${lazy ? "lazy" : undefined}
    onError=${() => { setBroken(true); if (onError) onError(); }} />`;
}
