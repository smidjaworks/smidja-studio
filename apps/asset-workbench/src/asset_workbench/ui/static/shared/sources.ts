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
import { w, tw } from "../lib/i18n.js";
import { media, ofLibrary } from "../lib/media.js";

// A picture as code holds it: its source `kind` and `id`, or a catalog link's `ref` (a frame
// set's with its `project`), and what the records read off it. Callers pass whole renders,
// library entries and lineage nodes, which carry more.
export type PictureRef = {
  kind?: string | null;
  id?: string | number | null;
  ref?: string | null;
  project?: string | null;
  media?: string | null;
  label?: string | null;
};

export type Source = {
  thumbUrl: (picture: PictureRef, w?: number) => string;
  imageUrl: (picture: PictureRef) => string;
  word: (picture: PictureRef) => string;
  media: (picture: PictureRef) => string;
  name: (picture: PictureRef) => string;
  home: string | null;
  field: string | null;
  starred: boolean;
};


// Whether an id is of a picture kept in the project's references/ (kept_sources.tsx), which goes
// wherever a render's id would.
export const isKeptId = (id: unknown): boolean => typeof id === "string" && id.startsWith("ref:");

// What an asset is, by the library's kinds and the media a render can be.
const KIND_WORDS: Record<string, string> = {
  still: w("still"), clip: w("clip"), track: w("track"), sheet: w("sheet"), animation: w("animation"),
  image: w("image"), video: w("video"), audio: w("audio"),
};

// A kind as a tile, a menu or a fact says it; "" for none.
export const assetKindWord = (kind: string | null | undefined): string => (kind ? tw(KIND_WORDS[kind] ?? kind) : "");

// A link names its target `ref`; everything else `id`.
const rawIdOf = (picture: PictureRef) => (picture.ref !== undefined ? picture.ref : picture.id);
const idOf = (picture: PictureRef): string => String(rawIdOf(picture));

export const SOURCES: Record<string, Source> = {
  render: {
    thumbUrl: (picture, w) => api.generate.thumbUrl(idOf(picture), w),
    imageUrl: (picture) => api.generate.imageUrl(idOf(picture)),
    // What the library would call it (still, clip, track): drawn with tw() in the history panel.
    word: (picture) => (picture.media && media(picture.media).library_kind) || w("render"),
    media: (picture) => picture.media || "image",
    name: (picture) => picture.label || idOf(picture),
    home: null,
    field: "render_id",
    starred: true,
  },
  library: {
    thumbUrl: (picture, w) => api.library.thumbUrl(idOf(picture), w),
    imageUrl: (picture) => api.library.imageUrl(idOf(picture)),
    word: (picture) => picture.media || w("still"),
    media: (picture) => ofLibrary(picture.media)?.id || "build",
    name: (picture) => picture.label || idOf(picture),
    home: w("assets"),
    field: "library_id",
    starred: true,
  },
  // A picture of the board's own (a file name in the game's board pictures).
  board: {
    thumbUrl: (picture) => api.board.pictureUrl(idOf(picture)),
    imageUrl: (picture) => api.board.pictureUrl(idOf(picture)),
    word: () => w("board picture"),
    media: () => "image",
    name: (picture) => picture.label || idOf(picture),
    home: w("board"),
    field: "board",
    starred: false,
  },
  frameset: {
    thumbUrl: (picture, w) => api.framesets.thumbUrl(picture.project, idOf(picture), w),
    imageUrl: (picture) => api.framesets.thumbUrl(picture.project, idOf(picture), 640),
    word: () => w("frame set"),
    media: () => "frames",
    name: (picture) => idOf(picture),
    home: null,
    field: null,
    starred: false,
  },
};

// The record for a picture (or a kind's name); a render when the kind is unknown.
export function sourceOf(picture: PictureRef | string | null | undefined): Source {
  const kind = typeof picture === "string" ? picture : picture && picture.kind;
  return (kind && SOURCES[kind]) || SOURCES.render;
}

// Whether a picture is an audio track, whose thumbnail is drawn as its waveform (Thumb).
export const isTrack = (picture: PictureRef | null | undefined): boolean =>
  !!picture && picture.kind !== "frameset" && sourceOf(picture).media(picture) === "audio";

// Whether a kind is one of the pictures a request can be sent (a render, a library file).
export const isSendable = (kind: string): boolean => !!(SOURCES[kind] && SOURCES[kind].field);

// One string per picture, for sets and keys: a frame set is only unique with its project.
export function keyOf(picture: PictureRef): string {
  return picture.kind === "frameset"
    ? "frameset:" + JSON.stringify([picture.project, rawIdOf(picture)])
    : `${picture.kind}:${rawIdOf(picture)}`;
}

export type KeyedPicture = { kind: string; ref: string; project?: string | null };

export function fromKey(key: string): KeyedPicture {
  const at = key.indexOf(":");
  const kind = key.slice(0, at);
  if (kind !== "frameset") return { kind, ref: key.slice(at + 1) };
  const [project, ref] = JSON.parse(key.slice(at + 1)) as [string | null, string];
  return { kind, ref, project };
}
