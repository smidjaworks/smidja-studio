// The two things the edit dialog does (edit_pictures.tsx) and the words of each: an edit with a
// pipeline, whose text is an instruction, and a variant (make from canvas 2026-11-15, 2A), whose
// text is the prompt that made the picture with what should differ changed. Each is a kind of
// its own among the dialog sessions, so a picture can have an edit and a variant under way.

import { t, tn } from "../lib/i18n.js";

// A picture to edit: a held render of this project (`render`), or a library entry (`library`).
export type EditPicture = { key: string; render?: string; library?: string; thumb: string; label?: string; seed?: number | null };

type Pictures = ReadonlyArray<EditPicture>;

export type EditMode = {
  // The dialog's kind among the dialog sessions; its session is `<kind>:<the pictures' keys>`.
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
  made: (results: string) => string;
  madeSome: (results: string, lost: number) => string;
  failed: (why: string) => string;
};

export const EDIT = "edit";
export const VARIANT = "variant";

export const EDIT_MODE: EditMode = {
  kind: EDIT, isVariant: false, tag: "edited",
  title: (pictures) => tn(pictures.length, "edit {n} render with a pipeline", "edit {n} renders with a pipeline"),
  kept: () => t("kept in assets as edits, linked to what they were made from"),
  go: (total) => tn(total, "render {n}", "render {n}"),
  notReady: () => t("choose a pipeline and write an instruction"),
  job: (pictures) => t("editing {what}", { what: tn(pictures.length, "{n} picture", "{n} pictures") }),
  launched: (total) => tn(total, "rendering {n} edit. Carry on; it is followed in the title bar.",
    "rendering {n} edits. Carry on; they are followed in the title bar."),
  made: (results) => t("{made} · in assets as edits", { made: results }),
  madeSome: (results, lost) => t("{made}, {lost} not made · in assets as edits", { made: results, lost }),
  failed: (why) => t("the edit did not run: {why}", { why }),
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
  made: (results) => t("{made} · in assets as variants", { made: results }),
  madeSome: (results, lost) => t("{made}, {lost} not made · in assets as variants", { made: results, lost }),
  failed: (why) => t("the variants did not run: {why}", { why }),
};
