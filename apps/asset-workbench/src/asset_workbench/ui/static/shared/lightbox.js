"use strict";

// The enlarge view: one render at full size beside what it was rendered with. A clip
// plays in a <video> and a track in an <audio>, with the same panel beside them.
// `Lightbox` takes ready items; `RenderLightbox` looks a render's items up by id,
// for the places that only know ids (the job panel).
//
// One viewer for every asset (assets canvas 2026-10-31, 7B): details (file, tags, prompt,
// negative prompt, parameters), history, made from and more like this. A place that names itself
// (`place`) shows the sections it chose (lib/show_parts.js), changed from the eye in the head;
// a section with nothing to say is left out rather than shown empty.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { copyText } from "../lib/download.js";
import { IconCheck, IconCopy, IconExternal, IconEye, IconStar } from "../ui/icons.js";
import { MenuButton } from "../ui/menus.js";
import { t, tw } from "../lib/i18n.js";
import { ROWS, useShown } from "../lib/show_parts.js";
import { Tabs } from "../ui/tabs.js";
import { useBanner } from "../ui/banner.js";
import { mediaOf, unitOf } from "./pipeline_kind.js";
import { Media } from "./media.js";
import { playerKey } from "./player_keys.js";
import { History } from "./history.js";
import { OpenIn } from "./open_in.js";
import { ItemMenu } from "./item_menu.js";
import * as api from "../lib/api.js";
import { useKeys } from "../lib/keys.js";
import { defineKeys, handle } from "../lib/keymap.js";

// The lightbox's own keys, in the viewer scope (viewer_shell.js has the shared ones).
defineKeys("viewer", {
  use: { keys: ["enter"], label: "use", fixed: true },
  keep: { keys: ["k"], label: "keep" },
  remove: { keys: ["delete", "backspace"], label: "delete" },
  star: { keys: ["s"], label: "star" },
  more: { keys: ["m"], label: "more like this" },
  tags: { keys: ["t"], label: "tags" },
});
import { bytesText, clamp, dayText, sizeText } from "../lib/format.js";
import { closeOnSelf, StageNav, useViewerKeys, ViewerShell } from "./viewer_shell.js";
import { Facts } from "../ui/facts.js";
import { indexById } from "../lib/collections.js";
import { TagEditor } from "./tag_editor.js";
import { tagsOf } from "./filter_bar.js";
import { useMarked } from "./marks.js";

// [key in params, label shown]; a value the render did not record reads "not recorded". The
// size and the file's size are the file section's.
const FIELDS = [
  ["seed", "seed"],
  ["steps", "steps"],
  ["cfg", "cfg"],
  ["sampler", "sampler"],
  ["scheduler", "scheduler"],
  ["denoise", "denoise"],
  ["render_seconds", "render time"],
  ["workflow", "workflow"],
];

const TRACK_FIELDS = FIELDS.filter(([key]) => ["seed", "steps", "cfg", "render_seconds", "workflow"].includes(key));
// Every section, for a viewer no place named (the job panel's).
const EVERY = new Set(ROWS.viewer.map(([id]) => id));

function shown(item, key) {
  const p = item.params || {};
  if (key === "seed") return item.seed;
  // A render's size is in its params; a library sheet's or animation's on the entry itself.
  if (key === "size") return sizeText(p.width, p.height) || sizeText(item.width, item.height) || null;
  if (key === "file_size") return item.file_size == null ? null : bytesText(item.file_size);
  if (key === "render_seconds") return p.render_seconds == null ? null : `${p.render_seconds} s`;
  return p[key];
}

function TextBlock({ label, text, onCopy }) {
  return html`<section class="lbx-block">
    <div class="lbx-block-head">
      <span class="lbx-label">${label}</span>
      <span class="grow"></span>
      ${text && html`<button class="btn tonal small" onClick=${() => onCopy(text)}>
        <${IconCopy} size="sm" /> copy</button>`}
    </div>
    <p class=${"lbx-text" + (text ? "" : " none")}>${text || "not recorded"}</p>
  </section>`;
}

// items: [{src, fullSrc, prompt, seed, params, starred, tags}], index into it.
// onKeep/kept are passed only by the stage that owns a keep selection (the
// gallery), and onMark(item, change) by one that can star and tag; knownTags are
// the tags used elsewhere, offered when adding one. suggestOf(item) names a picture for describe's
// tag suggestions ({render_id} or {library_id}); without it the tags have no "suggest tags".
// onUse(item) adds a button (labelled useLabel) and Enter, for a picker that opens the viewer to choose;
// heading replaces the "image" in the title ("portrait for Fox Girl · 1 of 8").
// historyOf(item) names the item for its history ({kind, id, project?}); without it the panel has none.
// editorOf(item) names the image for opening in another program ({kind, id}, or null); without it there is no such button.
// alsoOf(item) adds the workbench's own actions to its ⋯ menu (shared/item_menu.js), before remove….
// onDelete(item) adds a delete button and the Delete key; the caller asks first and does the work.
// onBuildClip(item, {start, end}) and onFrameSaved(image) give a clip's player its build sprites
// and save this frame buttons (shared/clip_player.js).
// place names the place it opens in ("assets", "pickers"): its sections are that place's choice,
// with the eye in the head to change them; without one every section is shown.
export function Lightbox({ items, index, onIndex, onClose, onKeep, kept, onMark, onUse, onMore, onDelete, historyOf, editorOf, alsoOf, knownTags = [], suggestOf = null, useLabel = "use this", heading = "", onBuildClip, onFrameSaved, place = null }) {
  const item = items[index];
  const shownHere = useShown("viewer", place || "assets");
  const on = place ? shownHere.on : EVERY;
  const last = items.length - 1;
  const showBanner = useBanner();
  const go = (delta) => onIndex(clamp(index + delta, 0, last));
  const tagInput = useRef(null);
  const moreButton = useRef(null);
  const [tab, setTab] = useState("details");
  const focusMore = useRef(false);
  const focusTag = useRef(false);
  // m and t switch to the tab their control is on; focus it once that tab has painted.
  useEffect(() => {
    if (focusMore.current && tab === "more" && moreButton.current) moreButton.current.focus();
    if (focusTag.current && tab === "details" && tagInput.current) tagInput.current.focus();
    focusMore.current = focusTag.current = false;
  }, [tab]);

  // A modal layer: a dialog under the viewer (a picker) hears nothing, Escape included. Typing
  // a tag does not step images or toggle the star; Escape still closes.
  const onButton = (event) => !!event.target && /^(BUTTON|A)$/.test(event.target.tagName);
  const own = handle("viewer", {
    // Enter on a focused button already presses it.
    use: (event) => (onUse && item && !onButton(event) ? onUse(item) : false),
    keep: () => (onKeep && item ? onKeep(item) : false),
    remove: (event) => { if (!onDelete || !item) return false; event.preventDefault(); onDelete(item); },
    star: () => (onMark && item ? onMark(item, { starred: !item.starred }) : false),
    more: (event) => {
      if (!onMore) return false;
      event.preventDefault();
      focusMore.current = true;
      setTab("more");
      if (moreButton.current) moreButton.current.focus();
    },
    tags: (event) => {
      if (!onMark) return false;
      event.preventDefault();
      setTab("details");
      if (tagInput.current) tagInput.current.focus();
      else focusTag.current = true;
    },
  });
  useViewerKeys({ onClose, step: go, active: !!item, keys: (event, key) => {
    const target = event.target;
    // The player on the stage first: space plays; a clip's , . [ ] step and set its range.
    if (!(target && /^(INPUT|TEXTAREA|BUTTON|A)$/.test(target.tagName)) && playerKey(event, key)) return true;
    return own(event, key);
  } });

  if (!item) return null;
  const copy = copyText;
  const p = item.params;
  // A track has no negative prompt or size; its caption and lyrics are on the stage, under its player.
  const track = mediaOf(item) === "audio";
  // One part of the panel at a time; a tab the caller gave no way to fill is not offered.
  const tabs = [["details", "details"],
    ...(historyOf && on.has("history") ? [["history", "history"]] : []),
    ...(historyOf && on.has("made_from") ? [["made_from", t("made from")]] : []),
    ...(onMore && on.has("more") ? [["more", "more like this"]] : [])];
  // The file: its size in pixels and on disk, what it is, when it was made or kept.
  const fileFacts = [
    [t("size"), sizeText(p?.width, p?.height) || sizeText(item.width, item.height) || null, { mono: true }],
    [t("file size"), item.file_size == null ? null : bytesText(item.file_size), { mono: true }],
    [t("kind"), item.kind || mediaOf(item) || null],
    [t("saved"), item.created == null ? null : dayText(item.created, { year: true }), { mono: true }],
  ];
  const hasFile = fileFacts.some(([, value]) => value != null);
  const negative = p && p.negative;
  const shownTab = tabs.some(([id]) => id === tab) ? tab : "details";
  const main = html`<div class="lbx-stage" onClick=${closeOnSelf(onClose)}>
      <${Media} item=${item} src=${item.fullSrc || item.src} className="lbx-img" song=${true}
        clip=${{ onBuild: onBuildClip, onSaved: onFrameSaved, onError: (e) => showBanner.error(e) }} />
      <${StageNav} index=${index} last=${last} onGo=${(at) => onIndex(at)} />
      <div class="lbx-hint">left / right step · ${mediaOf(item) === "video" ? "space plays · , . a frame · [ ] the range · " : mediaOf(item) === "audio" ? "space plays · " : ""}${onKeep ? "k keeps · " : ""}${onMark ? "s stars · t adds a tag · " : ""}${onMore ? "m more like this · " : ""}${onDelete ? "del removes · " : ""}${onUse ? `enter: ${useLabel} · ` : ""}esc closes</div>
    </div>`;
  const tools = html`
        ${place && html`<${MenuButton} className="show-menu" label=${t("show sections")} title=${t("show sections")}
          icon=${html`<${IconEye} size="md" />`}
          items=${[...ROWS.viewer.map(([id, name]) => ({ id, label: tw(name), check: true, on: on.has(id) })), "divider",
            { id: "reset", label: t("reset to defaults"), disabled: !shownHere.own }]}
          onPick=${(id) => (id === "reset" ? shownHere.reset() : shownHere.toggle(id))} />`}
        ${onMark && html`<button type="button" class=${"icon-btn" + (item.starred ? " on" : "")} aria-pressed=${!!item.starred}
          aria-label=${item.starred ? "starred" : "star"} title=${item.starred ? "starred (s)" : "star (s)"}
          onClick=${() => onMark(item, { starred: !item.starred })}><${IconStar} size="md" filled=${!!item.starred} /></button>`}
        ${editorOf && editorOf(item) && html`<${OpenIn} key=${item.id} target=${editorOf(item)} file=${item.file} wide />`}
        <${ItemMenu} items=${[
            { id: "full", label: t("open full file"), icon: html`<${IconExternal} size="md" />`, onPick: () => window.open(item.fullSrc || item.src, "_blank", "noopener") },
            ...(alsoOf ? alsoOf(item) : []),
          ]}
          onRemove=${onDelete ? () => onDelete(item) : null} />`;
  const foot = (onUse || (onKeep && !onMark)) && html`
        <span class="grow"></span>
        ${onUse && html`<button class="btn filled" onClick=${() => onUse(item)}>${useLabel}</button>`}
        ${onKeep && !onMark && html`<button class=${"btn " + (kept ? "tonal on" : "filled")} onClick=${() => onKeep(item)}>
          ${kept ? html`<${IconCheck} size="sm" /> kept` : "keep"}</button>`}`;
  return html`<${ViewerShell} label="image details" main=${main} onClose=${onClose} tools=${tools} foot=${foot}
    title=${`${heading || unitOf(mediaOf(item), 1)} ${heading ? "· " : ""}${index + 1} of ${items.length}`}
    tabs=${tabs.length > 1 && html`<${Tabs} label="image details" tabs=${tabs} value=${shownTab} onChange=${setTab} />`}>
        ${shownTab === "details" && html`
          ${on.has("file") && hasFile && html`<section class="lbx-block lbx-file" aria-label=${t("file")}>
            <div class="lbx-label">${t("file")}</div>
            <${Facts} columns=${2} items=${fileFacts.filter(([, value]) => value != null)} label=${t("file")} />
          </section>`}
          ${onMark && html`<div class="lbx-marks">
            ${on.has("tags") && html`<${TagEditor} key=${item.id} tags=${tagsOf(item)} suggestions=${knownTags} inputRef=${tagInput}
              suggest=${suggestOf && mediaOf(item) === "image" ? suggestOf(item) : null}
              onAdd=${(tag) => onMark(item, { add_tags: [tag] })}
              onAddAll=${(list) => onMark(item, { add_tags: list })}
              onRemove=${(tag) => onMark(item, { remove_tags: [tag] })} />`}
            ${onKeep && html`<button class=${"btn " + (kept ? "tonal on" : "filled")} onClick=${() => onKeep(item)}>
              ${kept ? html`<${IconCheck} size="sm" /> kept` : "keep"}</button>`}
          </div>`}
          ${!track && on.has("prompt") && item.prompt && html`<${TextBlock} label="prompt" text=${item.prompt} onCopy=${copy} />`}
          ${!track && on.has("negative") && negative && html`<${TextBlock} label="negative prompt" text=${negative} onCopy=${copy} />`}
          ${on.has("parameters") && html`<section class="lbx-block">
            <div class="lbx-label">parameters</div>
            <${Facts} className="lbx-params" none="not recorded" items=${(track ? TRACK_FIELDS : FIELDS).map(([key, label]) => {
              const value = shown(item, key);
              return [label, value == null ? null : String(value), { mono: true, wide: key === "workflow" }];
            })} />
            ${!p && html`<p class="hint">this image has no recorded parameters; only the prompt and seed were kept.</p>`}
          </section>`}`}
        ${shownTab === "history" && html`<${History} key=${item.id} ...${historyOf(item)} />`}
        ${shownTab === "made_from" && html`<${History} key=${item.id + ":back"} ...${historyOf(item)} part="back" />`}
        ${shownTab === "more" && html`<${MoreCard} item=${item} onMore=${onMore} buttonRef=${moreButton} />`}
  <//>`;
}

// The button that hands this image's prompt to the prompts step. `onMore(item)` opens it;
// the render is launched from there.
function MoreCard({ item, onMore, buttonRef }) {
  const run = () => onMore(item);
  return html`<section class="lbx-block lbx-more">
    <p class="hint">opens the prompts step with this prompt added; you launch it from there</p>
    <button type="button" ref=${buttonRef} class="btn filled" onClick=${run}>
      add to prompts →</button>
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
  const byId = indexById(all);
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
  useKeys((event, key) => key === "escape" && (onClose(), true), { modal: true, typing: "escape" });
  return html`<div class="lbx-scrim" onClick=${onClose}>
    <div class="lbx-gone">these images are no longer in memory.</div></div>`;
}
