"use strict";

// A small picture of a render, a library file or a frame set, where only the picture is wanted:
// a strip of takes, a picker's tile, a link's preview, a step of an item's history. `item` is the
// picture as `{kind, id}` (or a catalog link's `{kind, ref, project}`), and its source (sources.js)
// says where the thumbnail is; `src` instead shows a picture that has its own url (a data url, a
// lineage node's thumb; "" when it has none). A picture that fails to load shows `fallback` (the first letter of what
// it is) instead of a broken image. Cards with actions are ImageTile; a picture at size is Media.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { sourceOf } from "./sources.js";

export const renderRef = (id) => ({ kind: "render", id });
export const libraryRef = (id) => ({ kind: "library", id });

// The `{kind, id}` (or frame set's `{kind, ref, project}`) a picker's item is shown by; its
// source kind is `from`, because a library entry's own `kind` is still, sheet, clip.
export const thumbRef = (img) => (img.from === "frameset" ? { kind: "frameset", ref: img.id, project: img.project } : { kind: img.from || "render", id: img.id });

// `w` is the width asked of the server, `alt` the text for a picture that says something.
// `onError` tells the caller too, for a strip that says its renders are gone.
export function Thumb({ item = null, src = null, w = 160, alt = "", lazy = true, className = "", fallback = null, title, onError }) {
  const [broken, setBroken] = useState(false);
  const url = src !== null ? src : item ? sourceOf(item).thumbUrl(item, w) : "";
  if (!url || broken) {
    const letter = fallback !== null ? fallback : item ? sourceOf(item).word(item).slice(0, 1) : "";
    return html`<span class=${"thumb-none" + (className ? " " + className : "")} aria-hidden="true">${letter}</span>`;
  }
  return html`<img class=${className || undefined} src=${url} alt=${alt} title=${title} loading=${lazy ? "lazy" : undefined}
    onError=${() => { setBroken(true); if (onError) onError(); }} />`;
}
