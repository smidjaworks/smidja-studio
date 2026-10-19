"use strict";

// The enlarge view: one render at full size beside what it was rendered with. A clip
// plays in a <video> and a track in an <audio>, with the same panel beside them.
// `Lightbox` takes ready items; `RenderLightbox` looks a render's items up by id,
// for the places that only know ids (the job panel).

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconCheck, IconCopy, IconStar, IconTrash, IconX } from "../ui/icons.js";
import { useBanner } from "../ui/banner.js";
import { TagEditor, tagsOf, useMarked } from "./marks.js";
import { PipelineIcon, mediaOf, unitOf } from "./pipeline_kind.js";
import { History } from "./history.js";
import { OpenIn } from "./open_in.js";
import * as api from "../lib/api.js";

// [key in params, label shown]; a value the render did not record reads "not recorded".
const FIELDS = [
  ["seed", "seed"],
  ["size", "size"],
  ["workflow", "workflow"],
  ["steps", "steps"],
  ["cfg", "cfg"],
  ["sampler", "sampler"],
  ["scheduler", "scheduler"],
  ["denoise", "denoise"],
  ["render_seconds", "render time"],
];

function shown(item, key) {
  const p = item.params || {};
  if (key === "seed") return item.seed;
  if (key === "size") return p.width && p.height ? `${p.width} x ${p.height}` : null;
  if (key === "render_seconds") return p.render_seconds == null ? null : `${p.render_seconds} s`;
  return p[key];
}

function Chevron({ dir }) {
  return html`<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor"
    stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path d=${dir < 0 ? "M10 3 5 8l5 5" : "m6 3 5 5-5 5"} /></svg>`;
}

function TextBlock({ label, text, onCopy }) {
  return html`<section class="lbx-block">
    <div class="lbx-block-head">
      <span class="lbx-label">${label}</span>
      <span class="grow"></span>
      ${text && html`<button class="btn tonal small" onClick=${() => onCopy(text)}>
        <${IconCopy} size=${12} /> copy</button>`}
    </div>
    <p class=${"lbx-text" + (text ? "" : " none")}>${text || "not recorded"}</p>
  </section>`;
}

// items: [{src, fullSrc, prompt, seed, params, starred, tags}], index into it.
// onKeep/kept are passed only by the stage that owns a keep selection (the
// gallery), and onMark(item, change) by one that can star and tag; knownTags are
// the tags used elsewhere, offered when adding one.
// onUse(item) adds a button (labelled useLabel) and Enter, for a picker that opens the viewer to choose;
// heading replaces the "image" in the title ("portrait for Fox Girl · 1 of 8").
// historyOf(item) names the item for its history ({kind, id, project?}); without it the panel has none.
// editorOf(item) names the image for opening in another program ({kind, id}, or null); without it there is no such button.
// onDelete(item) adds a delete button and the Delete key; the caller asks first and does the work.
export function Lightbox({ items, index, onIndex, onClose, onKeep, kept, onMark, onUse, onMore, onDelete, historyOf, editorOf, knownTags = [], useLabel = "use this one", heading = "" }) {
  const item = items[index];
  const last = items.length - 1;
  const go = (delta) => onIndex(Math.min(last, Math.max(0, index + delta)));
  const tagInput = useRef(null);
  const moreButton = useRef(null);

  useEffect(() => {
    const onKey = (event) => {
      // A dialog under the viewer (a picker) listens for Escape too: closing the viewer must not close it.
      if (event.key === "Escape") { event.stopPropagation(); return onClose(); }
      // Typing a tag must not step images or toggle the star.
      const target = event.target;
      if (target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA")) return;
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      if (event.key === "ArrowLeft") go(-1);
      else if (event.key === "ArrowRight") go(1);
      // Enter on a focused button already presses it.
      else if (onUse && item && event.key === "Enter" && !(target && /^(BUTTON|A)$/.test(target.tagName))) onUse(item);
      else if (onKeep && item && event.key.toLowerCase() === "k") onKeep(item);
      else if (onDelete && item && (event.key === "Delete" || event.key === "Backspace")) { event.preventDefault(); onDelete(item); }
      else if (onMark && item && event.key.toLowerCase() === "s") onMark(item, { starred: !item.starred });
      else if (onMore && event.key.toLowerCase() === "m") { event.preventDefault(); moreButton.current && moreButton.current.focus(); }
      else if (onMark && event.key.toLowerCase() === "t") { event.preventDefault(); tagInput.current && tagInput.current.focus(); }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [index, items.length, onClose, item, onMark, onUse, onKeep, onMore, onDelete]);

  if (!item) return null;
  const copy = (text) => navigator.clipboard && navigator.clipboard.writeText(text).catch(() => {});
  const p = item.params;
  return html`<div class="lbx-scrim" role="dialog" aria-modal="true" aria-label="image details"
    onClick=${(e) => { if (e.target === e.currentTarget) onClose(); }}>
    <div class="lbx-stage" onClick=${(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <button class="btn tonal small lbx-nav prev" aria-label="previous image"
        disabled=${index === 0} onClick=${() => go(-1)}><${Chevron} dir=${-1} /></button>
      <${Media} item=${item} />
      <button class="btn tonal small lbx-nav next" aria-label="next image"
        disabled=${index === last} onClick=${() => go(1)}><${Chevron} dir=${1} /></button>
      <div class="lbx-hint">left / right step · ${onKeep ? "k keeps · " : ""}${onMark ? "s stars · t adds a tag · " : ""}${onMore ? "m more like this · " : ""}${onDelete ? "del deletes · " : ""}${onUse ? `enter: ${useLabel} · ` : ""}esc closes</div>
    </div>
    <aside class="lbx-panel" aria-label="image details">
      <div class="lbx-head">
        <span class="lbx-title">${heading || unitOf(mediaOf(item), 1)} ${heading ? "· " : ""}${index + 1} of ${items.length}</span>
        <span class="grow"></span>
        <button class="icon-btn" aria-label="close" onClick=${onClose}><${IconX} size=${14} /></button>
      </div>
      <div class="lbx-body">
        ${onMark && html`<div class="lbx-marks">
          <button type="button" class=${"btn " + (item.starred ? "starred" : "tonal")} aria-pressed=${!!item.starred}
            onClick=${() => onMark(item, { starred: !item.starred })}>
            <${IconStar} size=${13} filled=${!!item.starred} /> ${item.starred ? "starred" : "star"}</button>
          ${onKeep && html`<button class=${"btn " + (kept ? "tonal on" : "filled")} onClick=${() => onKeep(item)}>
            ${kept ? html`<${IconCheck} size=${13} /> kept` : "keep"}</button>`}
        </div>
        <${TagEditor} key=${item.id} tags=${tagsOf(item)} suggestions=${knownTags} inputRef=${tagInput}
          onAdd=${(tag) => onMark(item, { add_tags: [tag] })}
          onRemove=${(tag) => onMark(item, { remove_tags: [tag] })} />`}
        <${TextBlock} label="prompt" text=${item.prompt} onCopy=${copy} />
        <${TextBlock} label="negative prompt" text=${p && p.negative} onCopy=${copy} />
        ${historyOf && html`<${History} key=${item.id} ...${historyOf(item)} />`}
        <section class="lbx-block">
          <div class="lbx-label">parameters</div>
          <dl class="lbx-params">
            ${FIELDS.map(([key, label]) => {
              const value = shown(item, key);
              return html`<dt>${label}</dt>
                <dd class=${value == null ? "none" : ""}>${value == null ? "not recorded" : String(value)}</dd>`;
            })}
          </dl>
          ${!p && html`<p class="hint">this image has no recorded parameters; only the prompt and seed were kept.</p>`}
        </section>
        ${onMore && html`<${MoreCard} item=${item} onMore=${onMore} buttonRef=${moreButton} />`}
      </div>
      <div class="lbx-foot">
        <a class="btn tonal" href=${item.fullSrc || item.src} target="_blank" rel="noopener">open full file</a>
        ${editorOf && editorOf(item) && html`<${OpenIn} key=${item.id} target=${editorOf(item)} wide />`}
        ${onDelete && html`<button class="btn text lbx-delete" onClick=${() => onDelete(item)}>
          <${IconTrash} size=${13} /> delete</button>`}
        <span class="grow"></span>
        ${onUse && html`<button class="btn filled" onClick=${() => onUse(item)}>${useLabel}</button>`}
        ${onKeep && !onMark && html`<button class=${"btn " + (kept ? "tonal on" : "filled")} onClick=${() => onKeep(item)}>
          ${kept ? html`<${IconCheck} size=${13} /> kept` : "keep"}</button>`}
      </div>
    </aside>
  </div>`;
}

// The render itself: a picture, a clip that plays, or a track with its player.
function Media({ item }) {
  const src = item.fullSrc || item.src;
  const media = mediaOf(item);
  if (media === "video")
    return html`<video key=${src} class="lbx-img" src=${src} controls loop preload="metadata"
      aria-label=${item.prompt || "a video clip"}></video>`;
  if (media === "audio")
    return html`<div class="lbx-audio k-audio">
      <span class="lbx-audio-icon"><${PipelineIcon} type="audio" size=${48} /></span>
      <audio key=${src} src=${src} controls preload="metadata" aria-label=${item.prompt || "an audio track"}></audio>
    </div>`;
  return html`<img class="lbx-img" src=${src} alt=${item.prompt || ""} />`;
}

// Render more images from this one's prompt: the count, and the button that starts it.
// `onMore(item, count)` returns a promise that settles when the render has.
function MoreCard({ item, onMore, buttonRef }) {
  const [count, setCount] = useState(8);
  const [busy, setBusy] = useState(false);
  const run = () => {
    setBusy(true);
    Promise.resolve(onMore(item, count)).finally(() => setBusy(false));
  };
  return html`<section class="lbx-block lbx-more">
    <div class="lbx-label">more like this</div>
    <div class="more-counts" role="group" aria-label="how many more">
      ${[4, 8, 16].map((n) => html`<button type="button" key=${n} aria-pressed=${n === count}
        class=${"btn small " + (n === count ? "filled" : "tonal")} onClick=${() => setCount(n)}>${n}</button>`)}
    </div>
    <p class="hint">same prompt, new seeds, rendered the way the last render was</p>
    <button type="button" ref=${buttonRef} class="btn filled" disabled=${busy} onClick=${run}>
      ${busy ? "rendering…" : `render ${count} more`}</button>
  </section>`;
}

// A render's images by id, in the order given. Fetches their details when opened,
// since the job panel only carries ids.
export function RenderLightbox({ ids, id, onClose }) {
  const [all, setAll] = useState(null);
  const [index, setIndex] = useState(Math.max(0, ids.indexOf(id)));
  const marked = useMarked(all || [], setAll, api.generate.mark, useBanner());
  useEffect(() => {
    api.generate.images().then((d) => setAll(d.images)).catch(() => setAll([]));
  }, []);
  if (all == null) return null;
  const byId = new Map(all.map((img) => [img.id, img]));
  const items = ids.filter((i) => byId.has(i)).map((i) => {
    const img = byId.get(i);
    return { ...img, src: api.generate.imageUrl(i) };
  });
  // After a restart the images are gone; say so rather than showing nothing.
  if (items.length === 0) return html`<${Gone} onClose=${onClose} />`;
  return html`<${Lightbox} items=${items} index=${Math.min(index, items.length - 1)}
    onIndex=${setIndex} onClose=${onClose}
    onMark=${(item, change) => marked.apply([item.id], change)}
    knownTags=${[...new Set(all.flatMap(tagsOf))]} />`;
}

function Gone({ onClose }) {
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);
  return html`<div class="lbx-scrim" onClick=${onClose}>
    <div class="lbx-gone">these images are no longer in memory.</div></div>`;
}
