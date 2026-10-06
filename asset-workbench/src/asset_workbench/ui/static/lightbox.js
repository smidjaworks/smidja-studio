"use strict";

// The enlarge view: one image at full size beside what it was rendered with.
// `Lightbox` takes ready items; `RenderLightbox` looks a render's items up by id,
// for the places that only know ids (the job panel).

import { useEffect, useState } from "./vendor/hooks.module.js";
import { html } from "./html.js";
import { IconCheck, IconCopy, IconX } from "./icons.js";
import * as api from "./api.js";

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

// items: [{src, fullSrc, prompt, seed, params}], index into it. onKeep/kept are
// passed only by the stage that owns a keep selection (the gallery).
export function Lightbox({ items, index, onIndex, onClose, onKeep, kept }) {
  const item = items[index];
  const last = items.length - 1;
  const go = (delta) => onIndex(Math.min(last, Math.max(0, index + delta)));

  useEffect(() => {
    const onKey = (event) => {
      if (event.key === "ArrowLeft") go(-1);
      else if (event.key === "ArrowRight") go(1);
      else if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [index, items.length, onClose]);

  if (!item) return null;
  const copy = (text) => navigator.clipboard && navigator.clipboard.writeText(text).catch(() => {});
  const p = item.params;
  return html`<div class="lbx-scrim" role="dialog" aria-modal="true" aria-label="image details"
    onClick=${(e) => { if (e.target === e.currentTarget) onClose(); }}>
    <div class="lbx-stage" onClick=${(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <button class="btn tonal small lbx-nav prev" aria-label="previous image"
        disabled=${index === 0} onClick=${() => go(-1)}><${Chevron} dir=${-1} /></button>
      <img class="lbx-img" src=${item.fullSrc || item.src} alt=${item.prompt || ""} />
      <button class="btn tonal small lbx-nav next" aria-label="next image"
        disabled=${index === last} onClick=${() => go(1)}><${Chevron} dir=${1} /></button>
      <div class="lbx-hint">left / right step · esc closes</div>
    </div>
    <aside class="lbx-panel" aria-label="image details">
      <div class="lbx-head">
        <span class="lbx-title">image ${index + 1} of ${items.length}</span>
        <span class="grow"></span>
        <button class="icon-btn" aria-label="close" onClick=${onClose}><${IconX} size=${14} /></button>
      </div>
      <div class="lbx-body">
        <${TextBlock} label="prompt" text=${item.prompt} onCopy=${copy} />
        <${TextBlock} label="negative prompt" text=${p && p.negative} onCopy=${copy} />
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
      </div>
      <div class="lbx-foot">
        <a class="btn tonal" href=${item.fullSrc || item.src} target="_blank" rel="noopener">open full file</a>
        <span class="grow"></span>
        ${onKeep && html`<button class=${"btn " + (kept ? "tonal on" : "filled")} onClick=${() => onKeep(item)}>
          ${kept ? html`<${IconCheck} size=${13} /> kept` : "keep"}</button>`}
      </div>
    </aside>
  </div>`;
}

// A render's images by id, in the order given. Fetches their details when opened,
// since the job panel only carries ids.
export function RenderLightbox({ ids, id, onClose }) {
  const [all, setAll] = useState(null);
  const [index, setIndex] = useState(Math.max(0, ids.indexOf(id)));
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
    onIndex=${setIndex} onClose=${onClose} />`;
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
