// A file from disk for the shared picker (picker.tsx): a file dropped, pasted or chosen there is
// read here, used once and not remembered.

import { imageFilesOf } from "../lib/hooks.js";
import { t } from "../lib/i18n.js";
import { base64Part, dataUrlOf } from "../lib/base64.js";

// The largest picture the server takes from disk (web/wire.py MAX_UPLOAD_BYTES), in MB.
export const MAX_PICTURE_MB = 64;

// A file read for sending: its name, its base64 bytes, and a data URL to preview it by.
export type ReadFile = { name: string; data: string; preview: string };

// The first image file a drop or a paste carries (lib/hooks.ts imageFilesOf has them all).
export const imageFileOf = (event: ClipboardEvent | DragEvent): File | undefined => imageFilesOf(event)[0];

// A DataURL's base64 part, with a preview for a strip. Rejects with a sentence.
export function readImageFile(file: File): Promise<ReadFile> {
  return dataUrlOf(file).then(
    (preview) => ({ name: file.name || "pasted.png", data: base64Part(preview), preview }),
    () => { throw new Error(t("the file could not be read")); });
}
