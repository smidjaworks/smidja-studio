// The shared picker's "from disk" place (picker.tsx): a file dropped, pasted or chosen, used once
// and not remembered.

import type { JSX } from "preact";
import { useRef } from "../vendor/hooks.module.js";
import { imageFilesOf, useFileDrop } from "../lib/hooks.js";
import { t } from "../lib/i18n.js";

// A file read for sending: its name, its base64 bytes, and a data URL to preview it by.
export type ReadFile = { name: string; data: string; preview: string };

// The first image file a drop or a paste carries (lib/hooks.ts imageFilesOf has them all).
export const imageFileOf = (event: ClipboardEvent | DragEvent): File | undefined => imageFilesOf(event)[0];

// A DataURL's base64 part, with a preview for a strip. Rejects with a sentence.
export function readImageFile(file: File): Promise<ReadFile> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve({ name: file.name || "pasted.png", data: String(reader.result).split(",")[1], preview: String(reader.result) });
    reader.onerror = () => reject(new Error(t("the file could not be read")));
    reader.readAsDataURL(file);
  });
}

type DiskProps = { onTake: (file: File) => void; multi: boolean };

// `multi`: a picker that picks several takes every file dropped or chosen, in order, one onTake each.
export function Disk({ onTake, multi }: DiskProps): JSX.Element {
  const fileInput = useRef<HTMLInputElement | null>(null);
  const take = (files: File[]) => (multi ? files : files.slice(0, 1)).forEach((file) => onTake(file));
  const [, dropHandlers] = useFileDrop(take);
  return (
    <div class="pkr-drop" {...dropHandlers}>
      <strong>{multi ? t("drop images here") : t("drop an image here")}</strong>
      <span class="hint">{multi ? t("or paste them, up to 12 MB each") : t("or paste one, up to 12 MB")}</span>
      <button type="button" class="btn tonal" onClick={() => fileInput.current?.click()}>{t("choose files…")}</button>
      <input ref={fileInput} type="file" accept="image/*" multiple={multi} hidden aria-label={multi ? t("choose image files") : t("choose an image file")}
        onChange={(event) => { take([...(event.currentTarget.files || [])]); event.currentTarget.value = ""; }} />
      <span class="hint">{t("A file from disk is used once and is not remembered.")}</span>
    </div>
  );
}
