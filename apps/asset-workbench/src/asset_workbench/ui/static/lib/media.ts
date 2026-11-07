// What a render can be, one record each, as the server's media.py says (lib/media.json, written
// from it; a test keeps it so): read the record's rule (does it play, what the library calls it,
// the target model a pipeline of it is written for) instead of testing the id. The words people
// read stay in shared/pipeline_kind.tsx. The JSON import keeps its `with` through the compile, as
// lib/nav.ts's does.

import MEDIA_JSON from "./media.json" with { type: "json" };

export type MediaId = "image" | "video" | "audio" | "text";

export type MediaRecord = {
  id: string;
  // What the library calls one: still, clip, track; null for text.
  library_kind: string | null;
  // picture, frame, waveform or none.
  thumb: string;
  playable: boolean;
  words: string;
  target_model: string | null;
};

const MEDIA = MEDIA_JSON as Record<string, MediaRecord>;

// The record for an id; an unknown or missing one is an image, the common case.
export const media = (id: string | null | undefined): MediaRecord => MEDIA[id ?? ""] ?? MEDIA.image;

// The media a library entry of `kind` is (still → image); undefined for one built from frames.
export const ofLibrary = (kind: string | null | undefined): MediaRecord | undefined =>
  Object.values(MEDIA).find((m) => m.library_kind === kind);

// The prompt target a pipeline of this kind is written for, until the person picks another.
export const targetModelOf = (id: string | null | undefined): string | undefined =>
  MEDIA[id ?? ""]?.target_model ?? undefined;
