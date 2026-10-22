"use strict";

// Choose one picture to work from: a render held in the project, an image kept in
// the library, or a file from disk, in the shared picker (picker.js), with the pictures
// used last time on top. It only picks: the caller holds the choice (onPick) and decides
// when it is final (onUse).

import { html } from "../lib/html.js";
import { useBanner } from "../ui/banner.js";
import { pipelineOf, runLabel, runOf } from "./gallery_scope.js";
import { isPicture } from "./pipeline_kind.js";
import { pref, setPref } from "../lib/prefs.js";
import { PickerBody } from "./picker.js";
import { isSendable, keyOf, sourceOf } from "./sources.js";

// A shared preference, as the library's pictures are; a render's id is only found in its own project.
const RECENT_PREF = "picture_picker.recent";
const RECENT_MAX = 6;

const baseName = (path) => String(path || "").split(/[\\/]/).pop();

function readRecent() {
  const list = pref(RECENT_PREF, []);
  return Array.isArray(list) ? list.filter((r) => r && typeof r.id === "string" && isSendable(r.kind)) : [];
}

// Called by the caller once a picture has actually been used, not when it was only looked at.
export function rememberPicture(picked) {
  if (!picked || !isSendable(picked.kind)) return;
  const rest = readRecent().filter((r) => !(r.kind === picked.kind && r.id === picked.id));
  setPref(RECENT_PREF, [{ kind: picked.kind, id: picked.id }, ...rest].slice(0, RECENT_MAX), { scope: "global" });
}

// A DataURL's base64 part, with a preview for the strip. Rejects with a sentence.
function readFile(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve({ name: file.name || "pasted.png", data: String(reader.result).split(",")[1], preview: reader.result });
    reader.onerror = () => reject(new Error("the file could not be read"));
    reader.readAsDataURL(file);
  });
}

function pickOf(img) {
  const kind = img.from;
  if (kind === "render") {
    const detail = ["renders", pipelineOf(img), runLabel(runOf(img)), img.seed != null ? "seed " + img.seed : null].filter(Boolean);
    return { kind, id: img.id, name: baseName(img.file) || img.id, detail: detail.join(" · "), preview: sourceOf(kind).thumbUrl(img, 200) };
  }
  const made = img.created ? new Date(img.created).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }) : null;
  return { kind, id: img.id, name: baseName(img.file) || img.id, detail: ["library", img.project, made].filter(Boolean).join(" · "), preview: sourceOf(kind).thumbUrl(img, 200) };
}

const EMPTY = {
  renders: "no renders held in this project yet; render something, or pick from the library",
  library: "the library is empty; keep some renders in the review step first",
};

export function PicturePicker({ picked, onPick, onUse }) {
  const showBanner = useBanner();
  const take = (file) => {
    if (!file) return;
    readFile(file).then((f) => onUse({ kind: "upload", name: f.name, data: f.data, preview: f.preview, detail: "from disk" }))
      .catch((e) => showBanner(e, true));
  };
  // Only pictures: a clip or a track is not something the workflow can load as one, and an animation
  // is not a single picture either (a sheet is fine to describe).
  const keep = (img) => isPicture(img) && img.kind !== "animation";
  const recent = (tab, all) => {
    const from = tab === "renders" ? "render" : "library";
    const byId = new Map(all.map((img) => [img.id, img]));
    return readRecent().filter((r) => r.kind === from && byId.has(r.id)).map((r) => byId.get(r.id));
  };
  return html`<${PickerBody} places=${["renders", "library", "disk"]} keep=${keep} recent=${recent} empty=${EMPTY}
    chosen=${picked ? [keyOf({ kind: picked.kind, id: picked.id })] : []}
    onClick=${(img) => onPick(pickOf(img))} onUse=${(img) => onUse(pickOf(img))} onTake=${take} />`;
}
