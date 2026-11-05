// Source pictures that are not renders: a file from disk or a library picture, copied into the
// project's references/ by the server (POST /generate/sources/keep) and chosen by its `ref:` id
// wherever a render's id would go (generate's start frame, the prompts step's source pictures).
// Shared by stages/generate_sources.tsx and stages/clip_sources.tsx.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { readImageFile } from "./picker.js";
import { Thumb, renderRef } from "./thumb.js";
import { bytesText } from "../lib/format.js";
import { t } from "../lib/i18n.js";

// The largest file kept as a source picture, as the server refuses a larger one.
const MAX_BYTES = 12 * 1024 * 1024;

// A source picture copied into the project's references/.
export type KeptPicture = { id: string; label: string; from: string; file: string; kept: true };

export const isKeptId = (id: unknown): boolean => typeof id === "string" && id.startsWith("ref:");

// A kept picture from its id alone, for one read back from prompts.json: the copy is named by the
// id, and `label` (the row's source label) is what it is shown by.
export const keptPicture = (id: string, label = "", from = "disk"): KeptPicture =>
  ({ id, label: label || t("a picture from disk"), from, file: "references/" + id.slice(4), kept: true });

export const keptWord = (image: { from?: string | null }): string => (image.from === "library" ? t("from assets") : t("from disk"));

export type KeptSources = {
  kept: Record<string, KeptPicture>;
  keepFile: (file: File) => Promise<KeptPicture>;
  keepFiles: (files: File[]) => Promise<KeptPicture[]>;
  keepLibrary: (item: { id: string }) => Promise<KeptPicture>;
};

// The kept pictures of this page, {id: {id, label, from: "disk" | "library", file, kept: true}};
// they last as long as the page, as the choices they are in do.
export function useKeptSources(): KeptSources {
  const [kept, setKept] = useState<Record<string, KeptPicture>>({});
  const add = (answer: Answer<"keepSource">): KeptPicture => {
    const picture: KeptPicture = { id: answer.id, label: answer.label, from: answer.from, file: answer.file, kept: true };
    setKept((now) => ({ ...now, [picture.id]: picture }));
    return picture;
  };
  const keepFile = (file: File): Promise<KeptPicture> => {
    if (file.size > MAX_BYTES) {
      return Promise.reject(new Error(t("{name} is {size}; a source image is at most 12 MB", { name: file.name, size: bytesText(file.size) })));
    }
    return readImageFile(file)
      .then((read: { name: string; data: string }) => api.generate.keepSource({ upload: { name: read.name, data: read.data } }))
      .then(add);
  };
  const keepLibrary = (item: { id: string }) => api.generate.keepSource({ library_id: item.id }).then(add);
  // Several files keep their order; one that is refused refuses the drop.
  const keepFiles = (files: File[]) => Promise.all(files.map(keepFile));
  return { kept, keepFile, keepFiles, keepLibrary };
}

// A source picture as SourcePicture draws it: a render by its id, or a kept copy.
export type SourceImage = { id: string; kept?: boolean; file?: string; label?: string; prompt?: string };

type SourcePictureProps = { image: SourceImage; w?: number; lazy?: boolean; onError?: () => void };

// A render by its id, a kept picture by its copy in the project.
export function SourcePicture({ image, w, lazy = false, onError }: SourcePictureProps): JSX.Element {
  return image.kept
    ? <Thumb src={api.prompts.referenceUrl(image.file ?? "", w)} alt={image.label} lazy={lazy} onError={onError} />
    : <Thumb item={renderRef(image.id)} w={w} alt={image.prompt} lazy={lazy} onError={onError} />;
}
