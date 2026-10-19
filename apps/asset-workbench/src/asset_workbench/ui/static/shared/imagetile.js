"use strict";

// The one thumbnail card. The gallery, the library, the batch viewer and the render
// lists all draw a picture with a caption and some actions; they used to carry a copy
// each, and only the gallery's could star. An action is drawn only when the page
// passes its handler, so a page asks for exactly what it supports and the markup
// (and its classes, which the tests and style.css find it by) stays the same everywhere.
//
// Two shapes, one prop (`compact`):
//   the card (default): `.gallery-tile`, a bordered card with its caption inside it.
//   the compact tile: `.rtile`, the square in a render list. It also draws the states
//   a render passes through (queued, held, running, failed, interrupted), so it is one
//   tile from the queue to the picture.

import { html } from "../lib/html.js";
import { IconCheck, IconExpand, IconPause, IconStop, IconTrash } from "../ui/icons.js";
import { PickTick, StarButton, TagChips } from "./marks.js";
import { MediaBadge } from "./pipeline_kind.js";

// A caption button must not also select or focus the tile under it.
const stopping = (fn) => (event) => {
  event.stopPropagation();
  fn();
};

// Card props:
//   item, src            the render or library entry and its thumbnail url
//   caption              what the first caption row says (default "seed N"); with `stacked`
//                        the actions drop to a row of their own
//   selected, kept, cursor, className   how the card looks; `at` is data-at for keyboard movement
//   badge, overlay       extra nodes on the picture; `badge` replaces the media badge
//   onClick              the whole card was clicked (select, focus)
//   onOpen               details button, and a double click on the picture unless dblOpen is false
//   tools                extra buttons in the caption, between details and delete (open in an editor)
//   onSelect             draws the selection tick (cards that are not selected by clicking them)
//   onStar, onDelete, onKeep, deleteLabel, deleteText
function Card({
  item, src, caption, stacked = false, selected = false, kept = false, cursor = false, className = "", at,
  badge, overlay, tools, onClick, onOpen, dblOpen = true, onSelect, onStar, onDelete,
  deleteLabel = "delete this render", deleteText = "", onKeep,
}) {
  const classes = "gallery-tile" + (kept ? " kept" : "") + (selected ? " picked" : "") +
    (cursor ? " cursor" : "") + (className ? " " + className : "");
  const actions = html`${onOpen && html`<button class="btn text small" aria-label="enlarge and show details"
      onClick=${stopping(onOpen)}><${IconExpand} size=${13} /> details</button>`}
    ${tools}
    ${onDelete && html`<button class=${"btn text small" + (deleteText ? "" : " tile-delete")} aria-label=${deleteLabel}
      onClick=${stopping(onDelete)}><${IconTrash} size=${13} />${deleteText && ` ${deleteText}`}</button>`}
    ${onKeep && html`<button type="button" class="kept-mark" aria-pressed=${kept}
      aria-label=${kept ? "kept; click to stop keeping it" : "keep this render"}
      onClick=${stopping(onKeep)}>${kept ? html`<${IconCheck} size=${13} /> kept` : "keep"}</button>`}`;
  return html`<div class=${classes} data-at=${at} onClick=${onClick}>
    <div class="thumb" onDblClick=${onOpen && dblOpen ? (e) => { if (!e.target.closest("button, input")) onOpen(); } : undefined}>
      <img loading="lazy" src=${src} alt=${item.prompt} />
      ${badge === undefined ? html`<${MediaBadge} item=${item} />` : badge}
      ${overlay}
      ${onSelect && html`<${PickTick} on=${selected} onClick=${onSelect} />`}
      ${onStar && html`<${StarButton} on=${item.starred} onClick=${onStar} />`}
    </div>
    ${stacked
      ? html`<div class="cap">${caption}</div><div class="cap tools">${actions}</div>`
      : html`<div class="cap">${caption || html`<span class="name">seed ${item.seed}</span>`}${actions}</div>`}
    <${TagChips} tags=${item.tags} />
  </div>`;
}

// Compact props:
//   status               queued | held | running | done | failed | aborted | skipped
//                        (held: its prompt is passed over for now; aborted: interrupted on
//                        purpose, not a failure; skipped: never sent, its prompt was stopped)
//   item                 what the badge and the running bar read (media, node, step, steps)
//   src, alt             the thumbnail, once done
//   caption              under the square ("seed 3", "image 2")
//   skipping             the run is stopping: queued tiles read "not rendered"
//   error, onRetry, retryLabel   the failed state's message and its retry button
//   onOpen               click or Enter enlarges (done only); onStar draws the star (done only)
function Compact({ status = "done", item = {}, src, alt, caption, skipping = false, error, onRetry, retryLabel, onOpen, onStar }) {
  const cls = "rbox " + ((status === "queued" && skipping) || status === "skipped" ? "skip" : status);
  let body = html`<span class="rbox-note">${(skipping && status === "queued") || status === "skipped" ? "not rendered" : "queued"}</span>`;
  if (status === "held") body = html`<span class="rbox-note"><${IconPause} size=${18} />held</span>`;
  else if (status === "aborted") body = html`<span class="rbox-note"><${IconStop} size=${16} />interrupted</span>`;
  if (status === "done" && src) body = html`<img src=${src} alt=${alt} /><${MediaBadge} item=${item} />`;
  else if (status === "running")
    body = html`<div class="rrun">
      <span class="rnode">${item.node || "starting"}</span>
      ${item.steps ? html`<div class="stepbar" role="progressbar" aria-label="Sampling steps"
          aria-valuemin="0" aria-valuemax=${item.steps} aria-valuenow=${item.step}>
          <span class="stripe" style=${`width: ${Math.round((100 * item.step) / item.steps)}%`}></span></div>
        <span class="rstep">step ${item.step} / ${item.steps}</span>`
        : html`<span class="rstep">waiting for ComfyUI</span>`}
    </div>`;
  else if (status === "failed")
    body = html`<div class="rfail"><b>Failed</b><span title=${error}>${error}</span>
      ${onRetry && html`<button class="btn tonal" aria-label=${retryLabel} onClick=${onRetry}>retry</button>`}</div>`;
  const openable = status === "done" && src && onOpen;
  return html`<div class="rtile">
    ${openable
      ? html`<div class=${cls + " lbx-open"} role="button" tabindex="0" aria-label="enlarge image"
          onClick=${onOpen}
          onKeyDown=${(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onOpen())}>${body}</div>`
      : html`<div class=${cls}>${body}</div>`}
    ${status === "done" && src && onStar && html`<${StarButton} on=${item.starred} onClick=${onStar} />`}
    <div class="rcap">${caption}</div>
  </div>`;
}

export function ImageTile({ compact = false, ...props }) {
  return compact ? html`<${Compact} ...${props} />` : html`<${Card} ...${props} />`;
}
