"use strict";

// The layers strip the build stages share (edit's canvas 2026-10-25, B2; compose's 5B): a head
// with + and the fold, one row per layer, top of the list drawn on top, and a foot with the
// selected row's opacity, the stage's own buttons and ⋯. A row is a thumbnail, its name (typed
// over on a double-click or when `nameAsk` asks), a line on what it is, then a lock when the stage
// has locks and the eye (alt+click shows only that row). Rows drag to a new place; a `fixed` row
// (edit's source) stays put, takes no drop and is not picked. Right-click a row for its menu,
// which the stage builds (ContextMenu). Props only: what the rows are and what they do is the
// stage's.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { t } from "../../lib/i18n.js";
import { Slider, TextField } from "./components.js";
import { IconChevronLeft, IconChevronRight, IconEye, IconEyeOff, IconLock, IconMore, IconPlus, IconUnlock } from "../../ui/icons.js";

/**
 * A row, top first: `id`, `name`, `kind` (the line under the name), `thumb` (drawn in place of an
 * empty `.layer-thumb`), `visible`, `on` (the selected one), `title` (the pick's), `locked`
 * (true or false draws the lock; left out, none), `fixed` with `fixedTitle` (a row that does not
 * move, pick or rename: its lock says why), `renamable` (default true), `eye` (default true),
 * `className` (more classes on the row).
 *
 * `onMove(from, to)` moves the row at `from` to `to`, both counted from the top among every row.
 * `onMenu(id, at)` opens a row's menu at the press, `at` = { x, y }. `opacity` ({ value, title,
 * onInput }) is the foot's slider for the selected row; `buttons` the foot's own; `onMore` the
 * foot's ⋯. `lockHint` says what a lock does, after "lock:" or "locked:".
 */
export function LayersStrip({
  rows, solo = null, open, onOpen, addLabel, addTitle, onAdd, onPick, onRename, onToggle, onSolo, onLock = null,
  onMove, onMenu, nameAsk = null, opacity = null, buttons = null, onMore = null, lockHint = "", className = "",
}) {
  const [naming, setNaming] = useState(null); // the id whose name is being typed
  const [draft, setDraft] = useState("");
  const [dragging, setDragging] = useState(null); // the index (from the top) of the row held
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
      <button type="button" class="square-btn" title=${t("layers")} aria-label=${t("show the layers")} onClick=${() => onOpen(true)}><${IconChevronRight} size="md" /></button>
    </div>`;
  }
  const startNaming = (row) => {
    if (row.fixed || row.renamable === false) return;
    setNaming(row.id);
    setDraft(row.name);
  };
  const endNaming = (keep) => {
    if (keep && naming) onRename(naming, draft);
    setNaming(null);
  };
  const lockTitle = (locked) => (locked ? t("locked: {hint}", { hint: lockHint }) : t("lock: {hint}", { hint: lockHint }));
  const lockable = rows.some((r) => r.locked !== undefined);
  const selected = rows.find((r) => r.on) || null;
  return html`<div class=${cls} role="region" aria-label=${t("layers")}>
    <div class="layers-head">
      <span>${t("layers")}</span>
      <button type="button" class="layers-icon" title=${addTitle} aria-label=${addLabel} onClick=${onAdd}>
        <${IconPlus} size="md" />
      </button>
      <button type="button" class="layers-icon" title=${t("fold the layers")} aria-label=${t("fold the layers")} onClick=${() => onOpen(false)}><${IconChevronLeft} size="md" /></button>
    </div>
    <ul class="layers-list">
      ${rows.map((row, at) => {
        if (row.fixed) {
          return html`<li key=${row.id} class=${"layer-row fixed" + (row.className ? " " + row.className : "")}>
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
        return html`<li key=${row.id}
          class=${"layer-row" + (row.on ? " on" : "") + (row.visible ? "" : " hidden") + (solo === row.id ? " solo" : "")
            + (row.locked ? " locked" : "") + (dragging === at ? " held" : "") + (row.className ? " " + row.className : "")}
          draggable=${named ? "false" : "true"}
          onDragStart=${(event) => { setDragging(at); event.dataTransfer.effectAllowed = "move"; }}
          onDragOver=${(event) => dragging !== null && event.preventDefault()}
          onDrop=${(event) => { event.preventDefault(); if (dragging !== null && dragging !== at) onMove(dragging, at); setDragging(null); }}
          onDragEnd=${() => setDragging(null)}
          onContextMenu=${(event) => { event.preventDefault(); onMenu(row.id, { x: event.clientX, y: event.clientY }); }}>
          <button type="button" class="layer-pick" aria-pressed=${!!row.on} title=${row.title}
                  onClick=${() => onPick(row.id)} onDblClick=${() => startNaming(row)}>
            ${row.thumb || html`<span class="layer-thumb"></span>`}
            <span class="layer-text">
              ${named
                ? html`<${TextField} bare label=${t("layer name")} value=${draft} maxLength=${40} autoFocus className="layer-name-input"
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
    <div class="layers-foot">
      ${opacity && html`<${Slider} layout="row" label=${t("opacity")} min="0" max="100" unit="%" value=${opacity.value}
        title=${opacity.title} onInput=${opacity.onInput} />`}
      <div class="layers-buttons">
        ${buttons}
        ${onMore && html`<button type="button" class="layers-icon" aria-label=${t("more layer actions")} title=${t("more layer actions")}
                disabled=${!selected} onClick=${(event) => selected && onMore(selected.id, { x: event.clientX, y: event.clientY })}>
          <${IconMore} size="md" />
        </button>`}
      </div>
    </div>
  </div>`;
}
