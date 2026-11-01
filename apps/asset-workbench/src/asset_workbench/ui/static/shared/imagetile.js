"use strict";

// The one thumbnail card. The gallery, the library, the batch viewer and the render
// lists all draw a picture with a caption and some actions; they used to carry a copy
// each, and only the gallery's could star. An action is drawn only when the page
// passes its handler, so a page asks for exactly what it supports and the markup
// (and its classes, which the tests and style.css find it by) stays the same everywhere.
//
// Four shapes:
//   the card (default): `.gallery-tile`, a bordered card with its caption inside it.
//   the compact tile: `.rtile`, the square in a render list. It also draws the states
//   a render passes through (queued, held, running, failed, interrupted), so it is one
//   tile from the queue to the picture.
//   the pick tile (`pick`): `.ptile`, the one tile every picker draws (shared/picker.js): a
//   square picture and a caption under it, a star, a full-size button and, when several are
//   chosen in order, the number it was chosen as.
//   the mini tile (`pick mini`): `.ptile-mini`, a small square toggle of a picture alone, in a row
//   of them (a picker's "used before", a character's references); `className` sets its size.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconCheck, IconExpand, IconPause, IconStar, IconStop } from "../ui/icons.js";
import { MediaBadge, mediaOf } from "./pipeline_kind.js";
import { TrackTile, TrackWave } from "./track_player.js";
import { StarButton } from "./star_button.js";
import { PickTick, TagChips } from "./marks.js";

// A caption button must not also select or focus the tile under it.
const stopping = (fn) => (event) => {
  event.stopPropagation();
  fn();
};

// Card props:
//   item, src            the render or library entry and its thumbnail url
//   caption              what the caption row says (default "seed N"); the keep toggle sits at
//                        its end, and the actions are icons on a row of their own, so neither
//                        row can outgrow the narrowest column
//   selected, kept, cursor, className   how the card looks; `at` is data-at for keyboard movement
//   badge, overlay       extra nodes on the picture; `badge` replaces the media badge
//   onClick              the whole card was clicked (select, focus)
//   onOpen               details button, and a double click on the picture unless dblOpen is false;
//                        openLabel / openTitle name the button where it opens something else
//   tools                the row's end: OpenIn and the item's ItemMenu, where remove… is
//   onSelect             draws the selection tick (cards that are not selected by clicking them)
//   onStar, onKeep
//   playSrc              a track's file: its tile is its waveform and plays it in place (shared/track_player.js)
function Card({
  item, src, playSrc, caption, selected = false, kept = false, cursor = false, className = "", at,
  badge, overlay, tools, onClick, onOpen, dblOpen = true, onSelect, onStar, onKeep, openLabel = "enlarge and show details", openTitle = "details",
}) {
  const classes = "gallery-tile" + (kept ? " kept" : "") + (selected ? " picked" : "") +
    (cursor ? " cursor" : "") + (className ? " " + className : "");
  const hasTools = onOpen || tools;
  return html`<div class=${classes} data-at=${at} onClick=${onClick}>
    <div class="thumb" onDblClick=${onOpen && dblOpen ? (e) => { if (!e.target.closest("button, input")) onOpen(); } : undefined}>
      ${playSrc && mediaOf(item) === "audio"
        ? html`<${TrackTile} id=${item.id} src=${playSrc} lyrics=${item.lyrics}
            label=${item.label || (item.seed != null ? `seed ${item.seed}` : "the track")} />`
        : html`<img loading="lazy" src=${src} alt=${item.prompt} />`}
      ${badge === undefined ? html`<${MediaBadge} item=${item} />` : badge}
      ${overlay}
      ${onSelect && html`<${PickTick} on=${selected} onClick=${onSelect} />`}
      ${onStar && html`<${StarButton} on=${item.starred} onClick=${onStar} />`}
    </div>
    <div class="cap">${caption || html`<span class="name">${item.seed != null ? "seed " + item.seed : item.label || "from disk"}</span>`}
      ${onKeep && html`<button type="button" class="kept-mark" aria-pressed=${kept}
        aria-label=${kept ? "kept; click to stop keeping it" : "keep this render"}
        onClick=${stopping(onKeep)}>${kept ? html`<${IconCheck} size="sm" /> kept` : "keep"}</button>`}</div>
    ${hasTools && html`<div class="cap tools">
      ${onOpen && html`<button type="button" class="icon-btn" aria-label=${openLabel} title=${openTitle}
        onClick=${stopping(onOpen)}><${IconExpand} size="md" /></button>`}
      ${tools}
    </div>`}
    <${TagChips} tags=${item.tags} />
  </div>`;
}

// A thumbnail asked for the moment its render ends can fail before the file is there; it is asked
// again a few times, a little later each, rather than left blank until something redraws it.
const RETRIES = 4;
function RetryImg({ src, alt }) {
  const [tries, setTries] = useState(0);
  useEffect(() => setTries(0), [src]);
  const url = tries ? `${src}${src.includes("?") ? "&" : "?"}try=${tries}` : src;
  const again = () => { if (tries < RETRIES) setTimeout(() => setTries((n) => n + 1), 400 * (tries + 1)); };
  return html`<img src=${url} alt=${alt} onError=${again} />`;
}

// Compact props:
//   status               queued | held | running | done | failed | aborted | skipped
//                        (held: its prompt is passed over for now; aborted: interrupted on
//                        purpose, not a failure; skipped: never sent, its prompt was stopped)
//   item                 what the badge and the running bar read (media, node, step, steps)
//   src, alt             the thumbnail, once done
//   playSrc              a track's file: its square is its waveform (TrackWave) instead of the thumbnail
//   caption              under the square ("seed 3", "image 2")
//   skipping             the run is stopping: queued tiles read "not rendered"
//   error, onRetry, retryLabel   the failed state's message and its retry button
//   onOpen               click or Enter enlarges (done only); onStar draws the star (done only)
function Compact({ status = "done", item = {}, src, playSrc, alt, caption, skipping = false, error, onRetry, retryLabel, onOpen, onStar }) {
  const cls = "rbox " + ((status === "queued" && skipping) || status === "skipped" ? "skip" : status);
  let body = html`<span class="rbox-note">${(skipping && status === "queued") || status === "skipped" ? "not rendered" : "queued"}</span>`;
  if (status === "held") body = html`<span class="rbox-note"><${IconPause} size="xl" />held</span>`;
  else if (status === "aborted") body = html`<span class="rbox-note"><${IconStop} size="lg" />interrupted</span>`;
  if (status === "done" && src) body = html`${playSrc && mediaOf(item) === "audio" ? html`<${TrackWave} src=${playSrc} title=${alt} />` : html`<${RetryImg} src=${src} alt=${alt} />`}<${MediaBadge} item=${item} />`;
  else if (status === "running")
    body = html`<div class="rrun">
      <span class="rnode">${item.node || "starting"}</span>
      ${item.steps ? html`<div class="stepbar" role="progressbar" aria-label="sampling steps"
          aria-valuemin="0" aria-valuemax=${item.steps} aria-valuenow=${item.step}>
          <span class="stripe" style=${`width: ${Math.round((100 * item.step) / item.steps)}%`}></span></div>
        <span class="rstep">step ${item.step} / ${item.steps}</span>`
        : html`<span class="rstep">waiting for ComfyUI</span>`}
    </div>`;
  else if (status === "failed")
    body = html`<div class="rfail"><b>failed</b><span title=${error}>${error}</span>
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

// Pick props:
//   thumb                the picture, drawn by the picker (a Thumb)
//   caption, sub         the caption line, and a second small line (the kind, the project)
//   on, order            chosen; `order` is its number when several are chosen in order
//   refused              why it cannot be chosen, in a few words ("not a picture"); the tile is greyed and disabled
//   starred              draws the star badge
//   title, label         the tooltip and the accessible name
//   onClick, onDblClick  choose it, use it at once
//   onEnlarge            the full-size button, and the space key on the tile
//   pointer              the hover/focus handlers a detail pane follows (usePointed)
function Pick({ thumb, caption, sub, on = false, order = null, refused = null, starred = false, title, label, badge, onClick, onDblClick, onEnlarge, pointer = {} }) {
  return html`<div class=${"ptile" + (on ? " on" : "") + (refused ? " refused" : "")}>
    <button type="button" class="ptile-pick" aria-pressed=${on} disabled=${!!refused} title=${refused || title}
      aria-label=${label} onClick=${onClick} onDblClick=${onDblClick}
      onKeyDown=${(e) => { if (e.key === " " && onEnlarge) { e.preventDefault(); onEnlarge(); } }}
      onKeyUp=${(e) => { if (e.key === " ") e.preventDefault(); }} ...${pointer}>
      ${thumb}
    </button>
    ${badge}
    ${starred && html`<span class="ptile-star" title="starred"><${IconStar} size="sm" filled=${true} /></span>`}
    ${order !== null && html`<span class="ptile-n">${order}</span>`}
    ${onEnlarge && !refused && html`<button type="button" class="ptile-zoom" aria-label="enlarge" title="enlarge (space)"
      onClick=${onEnlarge}><${IconExpand} size="sm" /></button>`}
    <div class="ptile-cap"><span>${refused || caption}</span>${sub && html`<small>${sub}</small>`}</div>
  </div>`;
}

// Mini props: thumb, on, title, label, className, onClick, onDblClick (as Pick's).
function Mini({ thumb, on = false, title, label, className = "", onClick, onDblClick }) {
  return html`<button type="button" class=${"ptile-mini" + (on ? " on" : "") + (className ? " " + className : "")}
    aria-pressed=${on} aria-label=${label} title=${title} onClick=${onClick} onDblClick=${onDblClick}>${thumb}</button>`;
}

export function ImageTile({ compact = false, pick = false, mini = false, ...props }) {
  if (pick) return mini ? html`<${Mini} ...${props} />` : html`<${Pick} ...${props} />`;
  return compact ? html`<${Compact} ...${props} />` : html`<${Card} ...${props} />`;
}
