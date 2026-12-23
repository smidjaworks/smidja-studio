// The two things the edit dialog does (edit_pictures.tsx) and the words of each: an edit with a
// pipeline, whose text is an instruction, and a variant (make from canvas 2026-11-15, 2A), whose
// text is the prompt that made the picture with what should differ changed. Since one entry,
// *edit…*, opens both (TODO canvas 2026-11-18, E1; edit_words.tsx switches them), the pictures
// have one session (`edit:<keys>`) whichever they ask; `variant` is the kind a variant session
// from before had, still drawn and followed.

import { t, tn } from "../lib/i18n.js";

// A picture to edit: a held render of this project (`render`), or a library entry (`library`).
export type EditPicture = { key: string; render?: string; library?: string; thumb: string; label?: string; seed?: number | null };

type Pictures = ReadonlyArray<EditPicture>;

// The longest instruction, or prompt, an edit render takes (the server's EditBody).
export const PROMPT_MAX = 4000;

export type EditMode = {
  // The mode's kind (a look's, a variation's are their sessions'; an edit and a variant share `edit`).
  kind: string;
  isVariant: boolean;
  // What the results are tagged with, and (on the server) named after: `<label> · <tag>`.
  tag: string;
  title: (pictures: Pictures) => string;
  kept: () => string;
  go: (total: number) => string;
  notReady: () => string;
  job: (pictures: Pictures) => string;
  launched: (total: number) => string;
  failed: (why: string) => string;
};

export const EDIT = "edit";
export const VARIANT = "variant";

export const EDIT_MODE: EditMode = {
  kind: EDIT, isVariant: false, tag: "edited",
  title: (pictures) => tn(pictures.length, "edit {n} render with a pipeline", "edit {n} renders with a pipeline"),
  kept: () => t("kept in assets as edits, linked to what they were made from"),
  go: (total) => tn(total, "render {n} edit", "render {n} edits"),
  notReady: () => t("choose a pipeline and write an instruction"),
  job: (pictures) => t("editing {what}", { what: tn(pictures.length, "{n} picture", "{n} pictures") }),
  launched: (total) => tn(total, "rendering {n} edit. Carry on; it is followed in the title bar.",
    "rendering {n} edits. Carry on; they are followed in the title bar."),
  failed: (why) => t("the edit failed: {why}", { why }),
};

// What a variant is of: the picture's name, or "this picture" for one without.
export const variantOf = (pictures: Pictures): string => t("a variant of {what}", { what: pictures[0]?.label || t("this picture") });

export const VARIANT_MODE: EditMode = {
  kind: VARIANT, isVariant: true, tag: "variant",
  title: variantOf,
  kept: () => t("they wait in assets, linked to what they were made from"),
  go: (total) => tn(total, "render {n} variant", "render {n} variants"),
  notReady: () => t("choose a pipeline and write the prompt"),
  job: variantOf,
  launched: (total) => tn(total, "rendering {n} variant. Carry on; it is followed in the title bar.",
    "rendering {n} variants. Carry on; they are followed in the title bar."),
  failed: (why) => t("the variants failed: {why}", { why }),
};

// A variation's picture: the character (picture 1) holding or wearing the items (pictures 2..),
// each in the slot it goes in. Its first result becomes the variation's picture and one of its
// references (the edit's `portrait_of`, saved by the server as it lands); all wait in assets.
// catalog › make › a variation… › items (stages/catalog/new_variation.tsx) puts the same set on the
// line in its own session; this kind is kept for the sessions a reload brings back. Its id is
// still "look", what those sessions were saved under before looks became variations.
export const LOOK = "look";

// The character (a variation, `id`) a picture is made for: `slots[i]` is the slot the item in picture i + 2 goes in.
export type LookOpen = { id: string; name: string; slots: string[] };

const lookOf = (pictures: Pictures): string => t("a picture of {what}", { what: pictures[0]?.label || t("this variation") });

export const LOOK_MODE: EditMode = {
  kind: LOOK, isVariant: false, tag: "variation",
  title: lookOf,
  kept: () => t("the first becomes the variation's picture and her reference; all wait in assets"),
  go: (total) => tn(total, "render {n} picture", "render {n} pictures"),
  notReady: () => t("choose a pipeline and write an instruction"),
  job: lookOf,
  launched: (total) => tn(total, "rendering {n} picture of the variation. Carry on; it is followed in the title bar.",
    "rendering {n} pictures of the variation. Carry on; they are followed in the title bar."),
  failed: (why) => t("the variation's picture failed: {why}", { why }),
};
