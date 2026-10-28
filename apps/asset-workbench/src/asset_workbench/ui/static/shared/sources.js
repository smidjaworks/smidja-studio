"use strict";

// Where a picture comes from, as one record per kind: a render held by a project, a file in the
// library, a picture on the board, or a frame set (shown by its first frame). Code holding a picture by its `{kind, id}`
// (a lineage node, a picked picture) or by a catalog link's `{kind, ref, project}` asks the record
// how to show it, name it and send it, instead of testing the kind itself. A new kind is a record here.
//
//   thumbUrl(it, w), imageUrl(it)   its pictures
//   word(it)                        what it is in a word: still, clip, track, sheet, frame set, render
//   media(it)                       the media its thumbnail ring is coloured by (.k-<media>)
//   name(it)                        its name for people
//   home                            where it is kept when that is not a project ("library"); null otherwise
//   field                           how a request names it (describe: render_id, library_id); null when it
//                                   cannot be sent as a picture
//   starred                         whether it carries a star

import * as api from "../lib/api.js";

const RENDER_WORDS = { image: "still", video: "clip", audio: "track" };
const LIBRARY_MEDIA = { still: "image", clip: "video", track: "audio" };

// A link names its target `ref`; everything else `id`.
const idOf = (it) => (it.ref !== undefined ? it.ref : it.id);

export const SOURCES = {
  render: {
    thumbUrl: (it, w) => api.generate.thumbUrl(idOf(it), w),
    imageUrl: (it) => api.generate.imageUrl(idOf(it)),
    word: (it) => RENDER_WORDS[it.media] || "render",
    media: (it) => it.media || "image",
    name: (it) => it.label || idOf(it),
    home: null,
    field: "render_id",
    starred: true,
  },
  library: {
    thumbUrl: (it, w) => api.library.thumbUrl(idOf(it), w),
    imageUrl: (it) => api.library.imageUrl(idOf(it)),
    word: (it) => it.media || "still",
    media: (it) => LIBRARY_MEDIA[it.media] || "build",
    name: (it) => it.label || idOf(it),
    home: "library",
    field: "library_id",
    starred: true,
  },
  // A picture of the board's own (a file name in the game's board pictures).
  board: {
    thumbUrl: (it) => api.board.pictureUrl(idOf(it)),
    imageUrl: (it) => api.board.pictureUrl(idOf(it)),
    word: () => "board picture",
    media: () => "image",
    name: (it) => it.label || idOf(it),
    home: "board",
    field: "board",
    starred: false,
  },
  frameset: {
    thumbUrl: (it, w) => api.catalog.framesetThumbUrl(it.project, idOf(it), w),
    imageUrl: (it) => api.catalog.framesetThumbUrl(it.project, idOf(it), 640),
    word: () => "frame set",
    media: () => "frames",
    name: (it) => idOf(it),
    home: null,
    field: null,
    starred: false,
  },
};

// The record for a picture (or a kind's name); a render when the kind is unknown.
export function sourceOf(it) {
  return SOURCES[typeof it === "string" ? it : it && it.kind] || SOURCES.render;
}

// Whether a picture is an audio track, whose thumbnail is drawn as its waveform (Thumb).
export const isTrack = (it) => !!it && it.kind !== "frameset" && sourceOf(it).media(it) === "audio";

// Whether a kind is one of the pictures a request can be sent (a render, a library file).
export const isSendable = (kind) => !!(SOURCES[kind] && SOURCES[kind].field);

// One string per picture, for sets and keys: a frame set is only unique with its project.
export function keyOf(it) {
  return it.kind === "frameset" ? "frameset:" + JSON.stringify([it.project, idOf(it)]) : `${it.kind}:${idOf(it)}`;
}

export function fromKey(key) {
  const at = key.indexOf(":");
  const kind = key.slice(0, at);
  if (kind !== "frameset") return { kind, ref: key.slice(at + 1) };
  const [project, ref] = JSON.parse(key.slice(at + 1));
  return { kind, ref, project };
}
