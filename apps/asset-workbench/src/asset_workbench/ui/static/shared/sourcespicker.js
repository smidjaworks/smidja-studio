"use strict";

// Choose several of the project's renders for a picture-to-video pipeline to start from,
// one clip prompt each. The order they are clicked in is the order the prompts are
// written in, so each tile wears its number. A clip or a track cannot be a first frame,
// and says so on its tile rather than being left out. It only picks: the caller holds
// the list (onUse) and decides what happens next.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconX } from "../ui/icons.js";
import { FilterBar, NO_FILTER, NoMatch, applyFilter } from "./marks.js";
import { MediaBadge, isPicture } from "./pipeline_kind.js";
import { PickCaption, PickDetail, usePointed } from "./pickdetail.js";
import * as api from "../lib/api.js";

export function SourcesPicker({ images, initial = [], onUse, onClose }) {
  const [chosen, setChosen] = useState(initial.filter((id) => images.some((i) => i.id === id)));
  const [filter, setFilter] = useState(NO_FILTER);
  const [last, setLast] = useState(null);
  const pointed = usePointed(images);

  useEffect(() => {
    const onKey = (event) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  // Newest first, as the gallery shows them.
  const all = [...images].reverse();
  const shown = applyFilter(all, filter);
  // Shift-click takes every picture between the last one clicked and this one, in view order.
  const click = (img, event) => {
    if (!isPicture(img)) return;
    pointed.clicked(img.id);
    if (event.shiftKey && last) {
      const from = shown.findIndex((i) => i.id === last);
      const to = shown.findIndex((i) => i.id === img.id);
      if (from >= 0 && to >= 0) {
        const range = shown.slice(Math.min(from, to), Math.max(from, to) + 1).filter(isPicture).map((i) => i.id);
        setChosen((now) => [...now, ...range.filter((id) => !now.includes(id))]);
        setLast(img.id);
        return;
      }
    }
    setChosen((now) => (now.includes(img.id) ? now.filter((id) => id !== img.id) : [...now, img.id]));
    setLast(img.id);
  };
  const n = chosen.length;

  return html`<div class="dialog-scrim" onClick=${(e) => e.target === e.currentTarget && onClose()}>
    <div class="dialog wide sources-picker" role="dialog" aria-label="choose source pictures">
      <div class="dialog-header">
        <span>choose source pictures</span>
        <span class="hint">this project's renders · the order you click is the prompt order</span>
        <span class="grow"></span>
        <button class="icon-btn" title="close" aria-label="close" onClick=${onClose}><${IconX} size=${15} /></button>
      </div>
      <div class="dialog-body">
        ${images.length === 0
          ? html`<p class="hint">the gallery is empty; render some pictures with an image pipeline first</p>`
          : html`<${FilterBar} items=${all} filter=${filter} onChange=${setFilter} shown=${shown.length} searchable=${true} />
            <div class="pick-split">
            ${shown.length === 0
              ? html`<${NoMatch} filter=${filter} total=${all.length} onClear=${() => setFilter(NO_FILTER)} />`
              : html`<div class="picker-grid sp-grid">
                ${shown.map((img) => {
                  const at = chosen.indexOf(img.id);
                  const picture = isPicture(img);
                  return html`<button key=${img.id} type="button"
                    class=${"picker-tile sp-tile" + (at >= 0 ? " on" : "") + (picture ? "" : " refused")}
                    aria-pressed=${at >= 0} disabled=${!picture}
                    title=${picture ? img.prompt : "a clip cannot start a clip; pictures only"}
                    aria-label=${picture ? `${img.label || img.prompt}${at >= 0 ? `, chosen ${at + 1}` : ""}` : "not a picture"}
                    onClick=${(e) => click(img, e)} ...${pointed.handlers(img.id)}>
                    <img src=${api.generate.thumbUrl(img.id, 200)} alt="" loading="lazy" />
                    <${PickCaption} img=${img} />
                    <${MediaBadge} item=${img} />
                    ${at >= 0 && html`<span class="sp-n">${at + 1}</span>`}
                    ${!picture && html`<span class="sp-why">not a picture</span>`}
                  </button>`;
                })}
              </div>`}
              <${PickDetail} img=${pointed.shown} />
            </div>`}
      </div>
      <div class="dialog-footer">
        <span><b>${n} chosen</b> <span class="hint">· click again to drop · shift-click a range</span></span>
        <span class="grow"></span>
        <button class="btn tonal" onClick=${onClose}>cancel</button>
        <button class="btn filled" disabled=${n === 0} onClick=${() => onUse(chosen)}>
          ${n === 0 ? "choose pictures" : `use ${n} picture${n === 1 ? "" : "s"}`}</button>
      </div>
    </div>
  </div>`;
}
