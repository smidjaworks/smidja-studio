// @ts-check
"use strict";

// What the list controls share (select.js, menus.js, query_input.js, color_box.js): the options
// normalised, a list fixed to the window under its box, the highlighted row kept in view, the
// rows drawn one way, and the change event every control sends.
//
// Custom controls, because the native ones can't be themed the same on every OS
// (the dropdown list stays light in dark mode, the number spinner is tiny) and
// can't carry a description beside an option. They keep the props, and the
// change-event shape, of the elements they replace -- onChange / onInput are
// called with { currentTarget: { value }, target: { value } } -- so a stage
// reads e.currentTarget.value exactly as before.

import { useEffect, useLayoutEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconCheck } from "./icons.js";

export const changed = (value) => ({ currentTarget: { value }, target: { value } });

// An option is "a", ["a", "Label", "description"], or { value, label, desc, detail, search }:
// `detail` is a second line under the label, `search` more words it is found by.
export function normalize(options) {
  return (options || []).map((o) =>
    Array.isArray(o)
      ? { value: String(o[0]), label: o[1] ?? String(o[0]), desc: o[2] || "" }
      : typeof o === "object" && o !== null
      ? { value: String(o.value), label: o.label ?? String(o.value), desc: o.desc || "", detail: o.detail || "", search: o.search || "",
          group: o.group || "", action: !!o.action, partial: !!o.partial }
      : { value: String(o), label: String(o), desc: "" }
  );
}

// Keep the highlighted row in view when arrowing through a long list.
export function useScrollToHighlight(listRef, open, hi) {
  useEffect(() => {
    if (!open || !listRef.current) return;
    const row = listRef.current.querySelector(".dd-opt.dd-hi");
    if (row && row.scrollIntoView) row.scrollIntoView({ block: "nearest" });
  }, [open, hi]);
}

export const LIST_MAX = 320; // tallest a list grows before it scrolls
export const LIST_GAP = 4;
export const EDGE = 8; // kept clear of the window's edges
export const SEARCH_AFTER = 8; // a list longer than this opens with a search field

// Where an open list goes. It is fixed to the window rather than placed under its box in
// the page, so a dialog that scrolls (the refine panel) cannot clip it. It opens under the
// box, or over it when there is more room above, as tall as that room allows, and is placed
// again whenever anything scrolls or the window changes size. Until it is measured it is
// drawn transparent, so it never flashes in the wrong place.
export function useAnchoredList(boxRef, listRef, open) {
  const [style, setStyle] = useState(null);
  // Before the browser paints, so the list is never seen, or found, where it was not put.
  useLayoutEffect(() => {
    if (!open) { setStyle(null); return undefined; }
    const place = () => {
      const box = boxRef.current;
      if (!box) return;
      const r = box.getBoundingClientRect();
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const below = vh - r.bottom - LIST_GAP - EDGE;
      const above = r.top - LIST_GAP - EDGE;
      const up = below < Math.min(LIST_MAX, 180) && above > below;
      const room = Math.max(60, Math.min(LIST_MAX, up ? above : below));
      const maxWidth = Math.min(420, vw - 2 * EDGE);
      const width = listRef.current ? Math.min(listRef.current.offsetWidth, maxWidth) : r.width;
      const left = Math.max(EDGE, Math.min(r.left, vw - EDGE - width));
      setStyle({
        left: `${left}px`, minWidth: `${Math.min(r.width, maxWidth)}px`, maxWidth: `${maxWidth}px`,
        maxHeight: `${room}px`,
        ...(up ? { bottom: `${vh - r.top + LIST_GAP}px` } : { top: `${r.bottom + LIST_GAP}px` }),
      });
    };
    place();
    window.addEventListener("resize", place);
    window.addEventListener("scroll", place, true);
    return () => {
      window.removeEventListener("resize", place);
      window.removeEventListener("scroll", place, true);
    };
  }, [open]);
  // Transparent rather than hidden, so the search field in it can take focus at once.
  return style || { opacity: 0, pointerEvents: "none", left: "0px", top: "0px" };
}

let listSeq = 0;

// A fresh id for an open list or popover, which its box names in aria-controls.
export const nextId = (prefix) => `${prefix}-${++listSeq}`;

// An option matches a search when its label, its description or its second line holds it.
export const matches = (row, needle) =>
  !needle || [row.label, row.desc, row.detail, row.search].some((t) => t && t.toLowerCase().includes(needle));

export function Options({ listRef, id, style, rows, hi, isOn, onPick, onHover, hit, search, empty, multiple = false }) {
  return html`<div class="dd-list" ref=${listRef} id=${id} style=${style} tabindex="-1">
    ${search}
    <div role="listbox" aria-multiselectable=${multiple ? "true" : undefined}>
      ${rows.map((row, i) => {
        const at = hit ? row.label.toLowerCase().indexOf(hit) : -1;
        // A heading over the first row of each group (a frame set's source).
        const heading = row.group && (i === 0 || rows[i - 1].group !== row.group)
          ? html`<div key=${"g:" + row.group} class="dd-group" role="presentation">${row.group}</div>` : null;
        return [heading, html`<div key=${row.value}
          class=${"dd-opt" + (row.detail ? " two" : "") + (row.action ? " dd-action" : "") + (i === hi ? " dd-hi" : "") + (isOn(row) ? " on" : "")}
          role="option" aria-selected=${isOn(row)}
          onMouseMove=${() => i !== hi && onHover(i)}
          onMouseDown=${(e) => { e.preventDefault(); onPick(row); }}>
          <span class="dd-main">
            <span class="dd-label">${at >= 0
              ? html`${row.label.slice(0, at)}<b>${row.label.slice(at, at + hit.length)}</b>${row.label.slice(at + hit.length)}`
              : row.label}</span>
            ${row.desc && html`<span class="dd-desc">${row.desc}</span>`}
            ${isOn(row) && html`<span class="dd-check"><${IconCheck} size="sm" /></span>`}
          </span>
          ${row.detail && html`<span class="dd-detail">${row.detail}</span>`}
        </div>`];
      })}
      ${rows.length === 0 && html`<div class="dd-empty">${empty}</div>`}
    </div>
  </div>`;
}
