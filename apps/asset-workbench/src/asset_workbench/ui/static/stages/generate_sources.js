"use strict";

// The "source image" field of the generate step, for a workflow that starts from a
// picture. One image for every prompt, or a different one for each: the person
// switches between the two, and the choices of the other mode are kept so a
// switch back loses nothing. One per prompt is a filmstrip: a row per prompt, the
// gallery beside it, and a click on a gallery image lands on the selected row. Above the
// gallery, the selected row's picture with the prompt its clip was written from (the base).
//
// A picture need not be a render: a file dropped or pasted on the field, or one from the
// library, is kept in the project (shared/kept_sources.js) and chosen by its `ref:` id like a render's.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { PickerBody, imageFilesOf } from "../shared/picker.js";
import { isStartPicture } from "../shared/imagepicker.js";
import { SourcePicture as Shown, keptWord, useFileDrop } from "../shared/kept_sources.js";
import { ChipGroup } from "../ui/chip.js";
import { pad } from "../lib/format.js";

const padded = (index) => pad(index + 1);

function Thumb({ image, text }) {
  return html`<div class=${"source-thumb" + (image ? " has" : "")}>
    ${image ? html`<${Shown} image=${image} w=${128} />` : text || "none"}
  </div>`;
}

// The selected row's picture, its prompt, and the base it was written from: the picture's own
// prompt, or the one edited on the prompts step. A picture chosen here instead of the one the
// prompt was written from is not what the clip was written from, so it says whose prompt it is.
// A kept picture has no prompt of its own and says where it came from.
function SourceDetail({ index, prompt, image, asWritten }) {
  const base = prompt.source && prompt.source.prompt;
  const own = asWritten || (!image && base);
  if (!image && !base) return null;
  return html`<section class="source-detail" aria-label="the selected prompt's picture">
    ${image && html`<${Shown} image=${image} w=${260} />`}
    <div class="source-detail-text">
      <span class="source-detail-head">prompt ${padded(index)}${prompt.label ? " · " + prompt.label : ""}</span>
      <p class="source-detail-prompt">${prompt.prompt}</p>
      ${image && image.kept
        ? html`<span class="source-detail-head">picture</span>
            <p class="source-detail-base source-kept-text">${keptWord(image)} · ${image.label} (no prompt of its own)</p>`
        : html`<span class="source-detail-head">${own ? "written from" : "picture's prompt"}${own && image && base !== image.prompt
            ? html` <span class="source-detail-edited">· edited on the prompts step</span>` : ""}</span>
          <p class="source-detail-base" aria-label=${own ? "written from" : "picture's prompt"}>${own ? base : image.prompt}</p>`}
    </div>
  </section>`;
}

// The first prompt after `from` (wrapping round) that has no image yet.
function nextEmpty(many, count, from) {
  for (let step = 1; step <= count; step += 1) {
    const index = (from + step) % count;
    if (!many[index]) return index;
  }
  return from;
}

// Pictures put on rows from `start`: the first on that row whatever it held, the rest on the
// empty rows after it. Returns the rows used; pictures past the last row are not used.
function placeOn(many, count, start, ids) {
  const next = { ...many };
  const rows = [];
  ids.forEach((id, k) => {
    let index = k === 0 ? start : rows[rows.length - 1] + 1;
    if (k > 0) while (index < count && next[index]) index += 1;
    if (index >= count) return;
    next[index] = id;
    rows.push(index);
  });
  return { next, rows };
}

// `fromPrompts` is {prompt index: render id} when the prompts carry the picture each starts
// from; a row still on its own picture says "from prompt". `keep` is useKeptSources(); `onOne`
// sets the one picture for every prompt; `pasteHere` takes a picture pasted anywhere on the page
// (the first field of a pipeline with several).
export function SourceField({
  source, slot, prompts, images, imageOf, disabled, onMode, onChoose, onMany, onOne, fromPrompts, keep, onToGallery,
  onError, pasteHere = false,
}) {
  const each = slot.mode === "each";
  const [selected, setSelected] = useState(0);
  const [note, setNote] = useState(null);
  const at = Math.min(selected, Math.max(0, prompts.length - 1));
  const many = slot.many;

  const assign = (id) => {
    const next = { ...many, [at]: id };
    onMany(next);
    setSelected(nextEmpty(next, prompts.length, at));
  };
  const fillRest = () => {
    const id = many[at] || Object.values(many).filter(Boolean).pop();
    if (!id) return;
    onMany(Object.fromEntries(prompts.map((_, i) => [i, many[i] || id])));
  };
  const cycle = () => {
    if (!images.length) return;
    onMany(Object.fromEntries(prompts.map((_, i) => [i, images[i % images.length].id])));
  };

  // Files from disk: on the one picture, or on the rows from `start`.
  const takeOne = (files) => keep.keepFile(files[0]).then((pic) => onOne(pic.id)).catch(onError);
  const takeRows = (start, files) => keep.keepFiles(files).then((pics) => {
    const { next, rows } = placeOn(many, prompts.length, start, pics.map((p) => p.id));
    onMany(next);
    setSelected(nextEmpty(next, prompts.length, rows.length ? rows[rows.length - 1] : start));
    if (pics.length > 1) {
      const left = pics.length - rows.length;
      setNote({
        text: `${rows.length} ${rows.length === 1 ? "picture" : "pictures"} from disk put on ${rows.length === 1 ? "prompt" : "prompts"} `
          + rows.map(padded).join(", ") + (left > 0 ? ` · ${left} more than the empty rows, not used` : ""),
        before: many,
      });
    } else setNote(null);
  }).catch(onError);
  const take = (files) => (each ? takeRows(at, files) : takeOne(files));
  const fromLibrary = (item) => keep.keepLibrary(item).then((pic) => assign(pic.id)).catch(onError);

  // A picture pasted while nothing that takes text has the focus; a picker's own paste comes first.
  useEffect(() => {
    if (!pasteHere || disabled) return;
    const onPaste = (e) => {
      if (e.defaultPrevented || (e.target.closest && e.target.closest("input, textarea, [contenteditable]"))) return;
      const files = imageFilesOf(e);
      if (!files.length) return;
      e.preventDefault();
      take(files);
    };
    document.addEventListener("paste", onPaste);
    return () => document.removeEventListener("paste", onPaste);
  });

  const [overOne, dropOne] = useFileDrop(takeOne, disabled);
  const [overSide, dropSide] = useFileDrop((files) => takeRows(at, files), disabled);

  const asWritten = (index) => !!fromPrompts && each && !!many[index] && fromPrompts[index] === many[index];
  const filled = fromPrompts ? prompts.filter((_, i) => asWritten(i)).length : 0;
  const one = imageOf(slot.one);
  return html`<div class="source-field">
    <div class="source-head">
      <span class="source-label">${source.label}</span>
      ${filled > 0 && html`<span class="source-from" title="the pictures the clip prompts were written from">filled from prompts · ${filled} of ${prompts.length}</span>`}
      <${ChipGroup} className="handoff-choices" label=${source.label + ": which images"} value=${each ? "each" : "all"}
        onChange=${onMode} disabled=${disabled} options=${[["all", "same for every prompt"], ["each", "one per prompt"]]} />
    </div>
    ${!each
      ? html`<div class=${"source-row source-drop" + (overOne ? " over" : "")} ...${dropOne}
          aria-label=${source.label + ": drop or paste a picture here"}>
          <${Thumb} image=${one} text=${overOne ? "drop" : "none"} />
          <button class="btn tonal" disabled=${disabled} onClick=${() => onChoose()}>
            ${one ? "change" : "choose from gallery"}</button>
          ${one && one.kept
            ? html`<span class="source-own">
                <span class="source-kept" aria-label="where the picture is from">${keptWord(one)} · ${one.label}</span>
                <button type="button" class="btn text small" disabled=${disabled} onClick=${() => onToGallery(one)}>add to gallery</button></span>`
            : one && html`<span class="source-own" title=${one.prompt}>
                <span class="source-detail-head">picture's prompt</span>
                <span class="source-own-text" aria-label="picture's prompt">${one.prompt}</span></span>`}
        </div>`
      : html`<div class="filmstrip">
          <ul class="source-list" aria-label="prompts">
            ${prompts.map((p, index) => html`<${FilmRow} key=${index} index=${index} prompt=${p} image=${imageOf(many[index])}
              on=${index === at} disabled=${disabled} asWritten=${asWritten(index)}
              onSelect=${() => setSelected(index)} onFiles=${(files) => takeRows(index, files)} />`)}
          </ul>
          <div class=${"filmstrip-side source-drop" + (overSide ? " over" : "")} ...${dropSide}>
            <div class="source-choose">
              <button class="btn tonal" disabled=${disabled || !prompts[at]} onClick=${() => onChoose(at)}>
                ${many[at] ? "change" : "choose"} prompt ${padded(at)}'s picture…</button>
              <span class="source-hint">or click one below, or drop or paste pictures from disk</span>
            </div>
            ${prompts[at] && html`<${SourceDetail} index=${at} prompt=${prompts[at]} image=${imageOf(many[at])}
              asWritten=${asWritten(at)} />`}
            ${note && html`<div class="source-note" role="status">${note.text}
              <button type="button" class="btn text small" onClick=${() => { onMany(note.before); setNote(null); }}>undo</button></div>`}
            <fieldset class="source-pick" disabled=${disabled} aria-label=${"use an image for prompt " + (at + 1)}>
              <${PickerBody} inline place="picker.inline" places=${["renders", "library", "disk"]} given=${{ renders: images }} detail=${false}
                keep=${(img) => img.from !== "library" || isStartPicture(img)}
                onClick=${(img) => (img.from === "library" ? fromLibrary(img) : assign(img.id))}
                onTake=${(file) => file && takeRows(at, [file])}
                empty=${{ renders: "the gallery is empty; render something first", library: "the library is empty" }} />
            </fieldset>
            <div class="source-tools">
              <button class="btn tonal small" disabled=${disabled} onClick=${fillRest}>fill the rest with this one</button>
              <button class="btn tonal small" disabled=${disabled || !images.length} onClick=${cycle}>cycle through the gallery</button>
              <button class="btn text small" disabled=${disabled} onClick=${() => onMany({})}>clear all</button>
            </div>
          </div>
        </div>`}
  </div>`;
}

// One prompt's row of the filmstrip: a click selects it, files dropped on it go on it (and, when
// several, on the empty rows after it).
function FilmRow({ index, prompt, image, on, disabled, asWritten, onSelect, onFiles }) {
  const [over, drop] = useFileDrop(onFiles, disabled);
  const state = image ? (asWritten ? "from prompt" : image.kept ? keptWord(image) : "chosen") : on ? "choosing…" : "needs an image";
  return html`<li ...${drop}>
    <button type="button" class=${"source-row pick" + (on ? " on" : "") + (over ? " over" : "")} aria-pressed=${on}
      disabled=${disabled} onClick=${onSelect}
      aria-label=${`prompt ${index + 1}: ${prompt.label || prompt.prompt}, ${image ? "has an image" : "needs an image"}`}>
      <span class="source-n">${padded(index)}</span>
      <${Thumb} image=${image} text=${over ? "drop" : on ? "…" : "none"} />
      <span class="source-text" title=${prompt.prompt}>${over ? `drop to put on prompt ${padded(index)}` : prompt.label || prompt.prompt}</span>
      <span class=${"source-state " + (image ? (image.kept && !asWritten ? "kept" : "ok") : "warn")}>${state}</span>
    </button>
  </li>`;
}
