"use strict";

// Gallery stage: keep or discard each rendered image, then save the keepers
// into the library. Shows this session's renders and the standing library.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../html.js";
import { useBanner } from "../banner.js";
import { IconCheck, IconExpand, IconTrash } from "../icons.js";
import { Lightbox } from "../lightbox.js";
import * as api from "../api.js";

export function GalleryStage({ onChanged }) {
  const showBanner = useBanner();
  const [images, setImages] = useState([]);
  const [kept, setKept] = useState(() => new Set());
  const [library, setLibrary] = useState([]);
  const [open, setOpen] = useState(null); // {from: "renders" | "library", at: index}

  const loadLibrary = () =>
    api.library.list().then((d) => setLibrary(d.entries)).catch(() => {});

  useEffect(() => {
    api.generate.images().then((d) => setImages(d.images)).catch((e) => showBanner(e, true));
    loadLibrary();
  }, []);

  const toggle = (id) => {
    const next = !kept.has(id);
    api.gallery
      .keep(id, next)
      .then(() =>
        setKept((set) => {
          const copy = new Set(set);
          next ? copy.add(id) : copy.delete(id);
          return copy;
        })
      )
      .catch((e) => showBanner(e, true));
  };

  const keepAll = () => {
    const ids = images.map((i) => i.id);
    api.gallery.keepAll(ids).then(() => setKept(new Set(ids))).catch((e) => showBanner(e, true));
  };

  const save = () =>
    api.gallery
      .save()
      .then((r) => {
        const notes = (r.notes || []).join("; ");
        showBanner(
          `saved ${r.saved} image${r.saved === 1 ? "" : "s"}` +
            (r.library ? ` to ${r.library}` : "") +
            (notes ? ` · ${notes}` : "")
        );
        onChanged && onChanged();
        return loadLibrary();
      })
      .catch((e) => showBanner(e, true));

  const remove = (id) =>
    api.library.remove(id).then(loadLibrary).catch((e) => showBanner(e, true));

  return html`
    <div class="stage">
      <div class="stage-head">
        <span class="stage-title">review renders</span>
        <span class="count">${kept.size} kept</span>
        <span class="grow"></span>
        <div class="actions">
          <button class="btn tonal" onClick=${keepAll} disabled=${images.length === 0}>keep all</button>
          <button class="btn filled" onClick=${save} disabled=${kept.size === 0}>save kept</button>
        </div>
      </div>
      <div class="stage-body">
        ${images.length === 0
          ? html`<div class="muted">Nothing rendered yet. Generate some images first.</div>`
          : html`<div class="gallery-grid">
              ${images.map(
                (img) => html`<div class=${"gallery-tile" + (kept.has(img.id) ? " kept" : "")}
                  onClick=${() => toggle(img.id)} key=${img.id}>
                  <div class="thumb">
                    <img loading="lazy" src=${api.generate.thumbUrl(img.id, 320)} alt=${img.prompt} />
                  </div>
                  <div class="cap"><span class="name">seed ${img.seed}</span>
                    <button class="btn text small" aria-label="enlarge and show details"
                      onClick=${(e) => { e.stopPropagation(); setOpen({ from: "renders", at: images.indexOf(img) }); }}>
                      <${IconExpand} size=${13} /> details</button>
                    <span class="kept-mark">
                      ${kept.has(img.id) ? html`<${IconCheck} size=${13} /> kept` : "keep"}</span></div>
                </div>`
              )}
            </div>`}
      </div>

      ${library.length > 0 &&
      html`<div class="stage-head section">
          <span class="stage-title">library</span>
          <span class="count">${library.length}</span>
        </div>
        <div class="stage-body">
          <div class="gallery-grid">
            ${library.map(
              (entry) => html`<div class="gallery-tile static" key=${entry.id}>
                <div class="thumb">
                  <img loading="lazy" src=${api.library.thumbUrl(entry.id, 320)} alt=${entry.prompt} />
                </div>
                <div class="cap"><span class="name">${entry.project || ""}</span>
                  <button class="btn text small" aria-label="enlarge and show details"
                    onClick=${() => setOpen({ from: "library", at: library.indexOf(entry) })}>
                    <${IconExpand} size=${13} /> details</button>
                  <button class="btn text small" onClick=${() => remove(entry.id)}>
                    <${IconTrash} size=${13} /> remove</button></div>
              </div>`
            )}
          </div>
        </div>`}
      ${open && html`<${Lightbox}
        items=${open.from === "renders"
          ? images.map((img) => ({ ...img, src: api.generate.imageUrl(img.id) }))
          : library.map((e) => ({ ...e, src: api.library.imageUrl(e.id) }))}
        index=${open.at} onIndex=${(at) => setOpen({ ...open, at })} onClose=${() => setOpen(null)}
        onKeep=${open.from === "renders" ? (img) => toggle(img.id) : undefined}
        kept=${open.from === "renders" && images[open.at] && kept.has(images[open.at].id)} />`}
    </div>
  `;
}
