"use strict";

// Source pictures that are not renders: a file from disk or a library picture, copied into the
// project's references/ by the server (POST /generate/sources/keep) and chosen by its `ref:` id
// wherever a render's id would go (generate's start frame, the prompts step's source pictures).
// Shared by stages/generate_sources.js and stages/clip_sources.js.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { dragsFiles, imageFilesOf, readImageFile } from "./picker.js";
import { Thumb, renderRef } from "./thumb.js";
import { bytesText } from "../lib/format.js";

// The largest file kept as a source picture, as the server refuses a larger one.
const MAX_BYTES = 12 * 1024 * 1024;

export const isKeptId = (id) => typeof id === "string" && id.startsWith("ref:");

// A kept picture from its id alone, for one read back from prompts.json: the copy is named by the
// id, and `label` (the row's source label) is what it is shown by.
export const keptPicture = (id, label = "", from = "disk") =>
  ({ id, label: label || "a picture from disk", from, file: "references/" + id.slice(4), kept: true });

export const keptWord = (image) => (image.from === "library" ? "from library" : "from disk");

// The kept pictures of this page, {id: {id, label, from: "disk" | "library", file, kept: true}};
// they last as long as the page, as the choices they are in do.
export function useKeptSources() {
  const [kept, setKept] = useState({});
  const add = (answer) => {
    const pic = { id: answer.id, label: answer.label, from: answer.from, file: answer.file, kept: true };
    setKept((now) => ({ ...now, [pic.id]: pic }));
    return pic;
  };
  const keepFile = (file) => {
    if (file.size > MAX_BYTES) {
      return Promise.reject(new Error(`${file.name} is ${bytesText(file.size)}; a source image is at most 12 MB`));
    }
    return readImageFile(file).then((f) => api.generate.keepSource({ upload: { name: f.name, data: f.data } })).then(add);
  };
  const keepLibrary = (item) => api.generate.keepSource({ library_id: item.id }).then(add);
  // Several files keep their order; one that is refused refuses the drop.
  const keepFiles = (files) => Promise.all(files.map(keepFile));
  return { kept, keepFile, keepFiles, keepLibrary };
}

// A render by its id, a kept picture by its copy in the project.
export function SourcePicture({ image, w, lazy = false, onError }) {
  return image.kept
    ? html`<${Thumb} src=${api.prompts.referenceUrl(image.file, w)} alt=${image.label} lazy=${lazy} onError=${onError} />`
    : html`<${Thumb} item=${renderRef(image.id)} w=${w} alt=${image.prompt} lazy=${lazy} onError=${onError} />`;
}

// Where files may be dropped: `over` while a drag of files is above it.
export function useFileDrop(onFiles, disabled) {
  const [over, setOver] = useState(false);
  const handlers = {
    onDragOver: (e) => {
      if (disabled || !dragsFiles(e)) return;
      e.preventDefault();
      e.stopPropagation();
      setOver(true);
    },
    onDragLeave: (e) => { if (!e.currentTarget.contains(e.relatedTarget)) setOver(false); },
    onDrop: (e) => {
      if (disabled || !dragsFiles(e)) return;
      e.preventDefault();
      e.stopPropagation();
      setOver(false);
      const files = imageFilesOf(e);
      if (files.length) onFiles(files);
    },
  };
  return [over, handlers];
}
