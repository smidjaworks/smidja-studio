"use strict";

// Gallery stage: keep or discard each rendered image, then save the keepers
// into the library (which has its own view, opened from the title bar). The
// renders can be starred and tagged, filtered by those marks, and marked in
// bulk; a star is "I like this", separate from "keep", which means "save it".

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useBanner } from "../ui/banner.js";
import { IconArrowRight, IconCheck, IconExpand } from "../ui/icons.js";
import { Lightbox } from "../shared/lightbox.js";
import { Marks, NO_FILTER, NoMatch, SelectBox, StarButton, TagChips, tagsOf, useMarked } from "../shared/marks.js";
import { BuildSheet } from "../shared/handoff.js";
import { ExportDialog } from "../shared/exportdialog.js";
import { NO_SCOPE, ScopeBar, applyScope, isScoped } from "../shared/gallery_scope.js";
import { saveBlob } from "../lib/download.js";
import * as api from "../lib/api.js";

export function GalleryStage({ onChanged, onOpenLibrary, onBuilt }) {
  const showBanner = useBanner();
  const [images, setImages] = useState([]);
  // The renders the "build sprites" sheet is open for, or null.
  const [building, setBuilding] = useState(null);
  const [kept, setKept] = useState(() => new Set());
  const [libraryCount, setLibraryCount] = useState(0);
  const [open, setOpen] = useState(null); // index into the shown renders
  // The renders the export dialog is open for, or null.
  const [exporting, setExporting] = useState(null);
  const [scope, setScope] = useState(NO_SCOPE);
  const scoped = applyScope(images, scope, kept);
  const renders = useMarked(scoped, setImages, api.generate.mark, showBanner);

  const loadLibraryCount = () =>
    api.library.list().then((d) => setLibraryCount(d.entries.length)).catch(() => {});

  useEffect(() => {
    api.generate.images().then((d) => setImages(d.images)).catch((e) => showBanner(e, true));
    loadLibraryCount();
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
        return loadLibraryCount();
      })
      .catch((e) => showBanner(e, true));

  const noun = (n) => `${n} image${n === 1 ? "" : "s"}`;
  // Each way out reports through the banner and says whether it worked, so the
  // dialog stays open (with the folder typed in it) when it did not.
  const exportZip = (chosen) =>
    api.generate
      .exportZip(chosen.map((img) => img.id))
      .then((blob) => {
        saveBlob(blob, "renders.zip");
        showBanner(`exported ${noun(chosen.length)} as renders.zip`);
        return true;
      })
      .catch((e) => { showBanner(e, true); return false; });
  const exportFolder = (chosen, folder) =>
    api.generate
      .exportFolder(chosen.map((img) => img.id), folder)
      .then((r) => {
        showBanner(`copied ${noun(r.written)} to ${r.folder}` + (r.renamed ? ` · ${r.renamed} renumbered, the old ones kept` : ""));
        return true;
      })
      .catch((e) => { showBanner(e, true); return false; });

  // The viewer steps through what the filter shows, so a starred-only view
  // opens onto starred images only.
  const lightboxItems = open === null
    ? []
    : renders.shown.map((img) => ({ ...img, src: api.generate.imageUrl(img.id) }));
  const at = Math.min(open ?? 0, lightboxItems.length - 1);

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
          : html`<${ScopeBar} images=${images} kept=${kept} scope=${scope} onChange=${setScope} />
            <${Marks} marked=${renders} items=${scoped} searchable=${true}
              onExport=${setExporting}
              onBuild=${onBuilt ? (chosen) => setBuilding(chosen) : undefined} />
            ${renders.shown.length === 0
              ? html`<${NoMatch} filter=${renders.filter} total=${images.length} narrowing=${isScoped(scope)}
                  onClear=${() => { renders.setFilter(NO_FILTER); setScope(NO_SCOPE); }} />`
              : html`<div class="gallery-grid">
              ${renders.shown.map(
                (img) => html`<div class=${"gallery-tile" + (kept.has(img.id) ? " kept" : "") +
                    (renders.selected.has(img.id) ? " picked" : "")}
                  onClick=${() => toggle(img.id)} key=${img.id}>
                  <div class="thumb">
                    <img loading="lazy" src=${api.generate.thumbUrl(img.id, 320)} alt=${img.prompt} />
                    <${SelectBox} on=${renders.selected.has(img.id)} onClick=${() => renders.toggleSelected(img.id)} />
                    <${StarButton} on=${img.starred} onClick=${() => renders.apply([img.id], { starred: !img.starred })} />
                  </div>
                  <div class="cap"><span class="name">seed ${img.seed}</span>
                    <button class="btn text small" aria-label="enlarge and show details"
                      onClick=${(e) => { e.stopPropagation(); setOpen(renders.shown.indexOf(img)); }}>
                      <${IconExpand} size=${13} /> details</button>
                    <span class="kept-mark">
                      ${kept.has(img.id) ? html`<${IconCheck} size=${13} /> kept` : "keep"}</span></div>
                  <${TagChips} tags=${img.tags} />
                </div>`
              )}
            </div>`}`}
      </div>

      ${onOpenLibrary && libraryCount > 0 && html`<div class="gallery-foot">
        <span>${libraryCount} image${libraryCount === 1 ? "" : "s"} in the library</span>
        <button type="button" class="rl-open" onClick=${onOpenLibrary}>
          open the library <${IconArrowRight} size=${11} /></button>
      </div>`}
      ${exporting && html`<${ExportDialog} count=${exporting.length} onClose=${() => setExporting(null)}
        onZip=${() => exportZip(exporting)} onFolder=${(folder) => exportFolder(exporting, folder)}
        onBuild=${onBuilt ? () => { setBuilding(exporting); return true; } : undefined} />`}
      ${building && html`<${BuildSheet} images=${building} onClose=${() => setBuilding(null)}
        onBuilt=${(result, then) => { setBuilding(null); onBuilt(result, then); }} />`}
      ${open !== null && lightboxItems.length > 0 && html`<${Lightbox}
        items=${lightboxItems} index=${at}
        onIndex=${setOpen} onClose=${() => setOpen(null)}
        onKeep=${(img) => toggle(img.id)} kept=${kept.has(lightboxItems[at].id)}
        onMark=${(item, change) => renders.apply([item.id], change)}
        knownTags=${[...new Set(images.flatMap(tagsOf))]} />`}
    </div>
  `;
}
