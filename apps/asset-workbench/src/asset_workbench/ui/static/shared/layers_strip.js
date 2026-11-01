"use strict";

// The layers strip (edit's canvas 2026-10-25, B2; compose's 5B; the board's list, board sidebar
// canvas 2026-11-01, A): a head with + and the fold, one row per layer or thing, and a foot. A row
// is a thumbnail, its name (typed over on a double-click or when `nameAsk` asks), a line on what
// it is, then a lock when the caller has locks and the eye (alt+click shows only that row). Rows
// drag to a new place; a `fixed` row (edit's source) stays put, takes no drop and is not picked.
// A row may stand under another (`depth`) and a row that holds others folds (`fold`). Right-click
// a row for its menu, which the caller builds (ContextMenu). Props only: what the rows are and
// what they do is the caller's. The build stages wrap it with their opacity slider
// (stages/build/layers_strip.js).

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { t } from "../lib/i18n.js";
import { TextField } from "../ui/fields.js";
import {
  IconChevronDown, IconChevronLeft, IconChevronRight, IconEye, IconEyeOff, IconLock, IconMore, IconPlus, IconUnlock,
} from "../ui/icons.js";

/**
 * A row, top first: `id`, `name`, `kind` (the line under the name), `thumb` (drawn in place of an
 * empty `.layer-thumb`), `visible`, `on` (a selected one), `title` (the pick's), `locked`
 * (true or false draws the lock; left out, none), `fixed` with `fixedTitle` (a row that does not
 * move, pick or rename: its lock says why), `renamable` (default true), `eye` (default true),
 * `depth` (how far it stands in, 0 or 1), `fold` ({ open, onFold }: it holds the rows under it),
 * `className` (more classes on the row).
 *
 * `onPick(id, event)` picks a row; `onDouble(id)` hears a double-click on a row that is not
 * renamed by it. `onHover(id | null)` hears the pointer over a row. `onMove(from, to)` moves the
 * row at `from` to `to`, both counted from the top among every row; without it rows do not drag.
 * `onMenu(id, at)` opens a row's menu at the press, `at` = { x, y }. `title` is the head's word,
 * `top` what stands between the head and the rows (a find field), `footTop` the foot's first part
 * (a stage's opacity slider, the board's relations), `buttons` the foot's own, `onMore` its ⋯; the
 * foot is left out when there is none of them. `foldLabel` and `showLabel` name the fold and the
 * folded tab's button (the layers', unless given); `nameMax` caps a typed name; `empty` is said when
 * there are no rows. `lockHint` says what a lock does, after "lock:" or
 * "locked:".
 */
export function LayersStrip({
  rows, solo = null, open, onOpen, title = null, addLabel, addTitle, onAdd, onPick, onDouble = null, onHover = null,
  onRename, onToggle = null, onSolo = null, onLock = null, onMove = null, onMenu, nameAsk = null, top = null, footTop = null,
  buttons = null, onMore = null, lockHint = "", className = "", empty = null, foldLabel = null, showLabel = null, nameMax = 40,
}) {
  const [naming, setNaming] = useState(null); // the id whose name is being typed
  const [draft, setDraft] = useState("");
  const [dragging, setDragging] = useState(null); // the index (from the top) of the row held
  const head = title || t("layers");
  // The name field takes the focus as it opens, whatever opened it (a double-click, F2, a menu).
  const nameRef = useRef(/** @type {HTMLInputElement | null} */ (null));
  useEffect(() => {
    if (naming && nameRef.current) { nameRef.current.focus(); nameRef.current.select(); }
  }, [naming]);
  useEffect(() => {
    const row = nameAsk && rows.find((r) => r.id === nameAsk.id && !r.fixed && r.renamable !== false);
    if (!row) return;
    if (!open) onOpen(true);
    setNaming(row.id);
    setDraft(row.name);
  }, [nameAsk]);
  const cls = "layers-strip" + (className ? " " + className : "");
  if (!open) {
    return html`<div class=${cls + " folded"}>
      <button type="button" class="layers-icon" title=${head} aria-label=${showLabel || t("show the layers")} onClick=${() => onOpen(true)}><${IconChevronRight} size="md" /></button>
    </div>`;
  }
  const startNaming = (row) => {
    if (row.fixed || row.renamable === false) {
      if (onDouble) onDouble(row.id);
      return;
    }
    setNaming(row.id);
    setDraft(row.name);
  };
  const endNaming = (keep) => {
    if (keep && naming) onRename(naming, draft);
    setNaming(null);
  };
  const lockTitle = (locked) => (locked ? t("locked: {hint}", { hint: lockHint }) : t("lock: {hint}", { hint: lockHint }));
  const lockable = rows.some((r) => r.locked !== undefined);
  const folds = rows.some((r) => r.fold || r.depth);
  const selected = rows.find((r) => r.on) || null;
  const hasFoot = footTop || buttons || onMore;
  // The fold's place: a chevron on a row that holds others, a blank on the rest so the names line up.
  const foldOf = (row) => (row.fold
    ? html`<button type="button" class="layers-icon layer-fold" aria-expanded=${row.fold.open}
        aria-label=${row.fold.open ? t("fold {name}", { name: row.name }) : t("unfold {name}", { name: row.name })}
        onClick=${() => row.fold.onFold(!row.fold.open)}>
        ${row.fold.open ? html`<${IconChevronDown} size="sm" />` : html`<${IconChevronRight} size="sm" />`}
      </button>`
    : folds && html`<span class="layer-fold blank" aria-hidden="true"></span>`);
  return html`<div class=${cls} role="region" aria-label=${head}>
    <div class="layers-head">
      <span>${head}</span>
      ${onAdd && html`<button type="button" class="layers-icon" title=${addTitle} aria-label=${addLabel} onClick=${onAdd}>
        <${IconPlus} size="md" />
      </button>`}
      <button type="button" class="layers-icon" title=${foldLabel || t("fold the layers")} aria-label=${foldLabel || t("fold the layers")}
        onClick=${() => onOpen(false)}><${IconChevronLeft} size="md" /></button>
    </div>
    ${top && html`<div class="layers-top">${top}</div>`}
    <ul class="layers-list" onPointerLeave=${() => onHover && onHover(null)}>
      ${!rows.length && empty && html`<li class="layers-empty hint">${empty}</li>`}
      ${rows.map((row, at) => {
        const depth = row.depth ? " depth-" + row.depth : "";
        if (row.fixed) {
          return html`<li key=${row.id} class=${"layer-row fixed" + depth + (row.className ? " " + row.className : "")}>
            ${foldOf(row)}
            <span class="layer-pick">
              ${row.thumb || html`<span class="layer-thumb"></span>`}
              <span class="layer-text">
                <span class="layer-name">${row.name}</span>
                <span class="layer-kind">${row.kind}</span>
              </span>
            </span>
            <span class="layers-icon" title=${row.fixedTitle}><${IconLock} size="sm" /></span>
          </li>`;
        }
        const named = naming === row.id;
        const drags = !!onMove && !named;
        return html`<li key=${row.id}
          class=${"layer-row" + depth + (row.on ? " on" : "") + (row.visible === false ? " hidden" : "") + (solo === row.id ? " solo" : "")
            + (row.locked ? " locked" : "") + (dragging === at ? " held" : "") + (row.className ? " " + row.className : "")}
          draggable=${drags ? "true" : "false"}
          onPointerEnter=${() => onHover && onHover(row.id)}
          onDragStart=${(event) => { if (!drags) return; setDragging(at); event.dataTransfer.effectAllowed = "move"; }}
          onDragOver=${(event) => dragging !== null && event.preventDefault()}
          onDrop=${(event) => { event.preventDefault(); if (dragging !== null && dragging !== at) onMove(dragging, at); setDragging(null); }}
          onDragEnd=${() => setDragging(null)}
          onContextMenu=${(event) => { event.preventDefault(); onMenu(row.id, { x: event.clientX, y: event.clientY }); }}>
          ${foldOf(row)}
          <button type="button" class="layer-pick" aria-pressed=${!!row.on} title=${row.title}
                  onClick=${(event) => onPick(row.id, event)} onDblClick=${() => startNaming(row)}>
            ${row.thumb || html`<span class="layer-thumb"></span>`}
            <span class="layer-text">
              ${named
                ? html`<${TextField} bare label=${t("layer name")} value=${draft} maxLength=${nameMax} inputRef=${nameRef} className="layer-name-input"
                    onInput=${(e) => setDraft(e.currentTarget.value)} onEnter=${() => endNaming(true)}
                    onKeyDown=${(e) => e.key === "Escape" && endNaming(false)} onBlur=${() => endNaming(true)} />`
                : html`<span class="layer-name">${row.name}</span>`}
              <span class="layer-kind">${row.kind}</span>
            </span>
          </button>
          ${row.locked !== undefined
            ? html`<button type="button" class=${"layers-icon lock" + (row.locked ? " on" : "")}
                  aria-label=${row.locked ? t("unlock {name}", { name: row.name }) : t("lock {name}", { name: row.name })}
                  aria-pressed=${row.locked} title=${lockTitle(row.locked)} onClick=${() => onLock && onLock(row.id)}>
                ${row.locked ? html`<${IconLock} size="sm" />` : html`<${IconUnlock} size="sm" />`}
              </button>`
            : lockable && html`<span class="layers-icon blank" aria-hidden="true"></span>`}
          ${row.eye !== false && html`<button type="button" class=${"layers-icon eye" + (solo === row.id ? " on" : "")}
                  aria-label=${row.visible ? t("hide {name}", { name: row.name }) : t("show {name}", { name: row.name })}
                  title=${row.visible ? t("hide (alt+click: show only this)") : t("show (alt+click: show only this)")}
                  onClick=${(event) => (event.altKey ? onSolo(row.id) : onToggle(row.id))}>
            ${row.visible ? html`<${IconEye} size="md" />` : html`<${IconEyeOff} size="md" />`}
          </button>`}
        </li>`;
      })}
    </ul>
    ${hasFoot && html`<div class="layers-foot">
      ${footTop}
      ${(buttons || onMore) && html`<div class="layers-buttons">
        ${buttons}
        ${onMore && html`<button type="button" class="layers-icon" aria-label=${t("more layer actions")} title=${t("more layer actions")}
                disabled=${!selected} onClick=${(event) => selected && onMore(selected.id, { x: event.clientX, y: event.clientY })}>
          <${IconMore} size="md" />
        </button>`}
      </div>`}
    </div>`}
  </div>`;
}
