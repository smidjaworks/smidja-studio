// @ts-check
"use strict";

// Things put in another order by dragging, the one way every list does it (sheet canvas
// 2026-11-03, O1): a row is held by its grip (a strip of tiles by the whole tile), the one held
// fades, an accent line marks where it lands, and alt+arrow moves the focused one a place, for
// the keyboard. `onMove(from, to)` takes places in the order shown, as lib/collections' moved().
//
//   const reorder = useReorder((from, to) => setRows(moved(rows, from, to)), { count: rows.length, axis: "x" });
//   const it = reorder.item(at);
//   html`<div class=${"tile" + it.className} ...${it.props}>…</div>`
//
//   <${ReorderList} items=${sets} keyOf=${(s) => s.name} onMove=${move} label="sets on this sheet"
//     renderItem=${(set, at) => html`…`} />

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { defineKeys, handle } from "../lib/keymap.js";
import { isTyping } from "../lib/keys.js";
import { t } from "../lib/i18n.js";
import { IconGrip } from "./icons.js";

// Heard on the item that has the focus (or holds it), never on the page.
defineKeys("lists", {
  earlier: { keys: ["alt+arrowup", "alt+arrowleft"], label: "move it a place earlier" },
  later: { keys: ["alt+arrowdown", "alt+arrowright"], label: "move it a place later" },
});

/**
 * @typedef {{
 *   className: string,
 *   props: Record<string, any>,
 *   grip: Record<string, any>,
 * }} ReorderItem
 */

/**
 * `axis` "y" draws the line above or below the target, "x" before or after it. With `grip`, an
 * item drags only from the element `item(at).grip` is spread on (a row with fields in it); else
 * the whole item drags. `count` is how many there are (alt+arrow stops at the last); `disabled`
 * leaves every item where it is.
 *
 * `before` drops an item *before* the one it lands on, wherever that one sits (the sheet's cells,
 * in a grid or packed by size, sheet canvas F2a): the line is always on its near side, and
 * `item(count)` is a place after the last that takes a drop but does not drag. `canDrop(from,
 * at)` turns a place away (no line, no drop); `onLift(event, at)` hears a drag start, to give it
 * a picture of its own. `onMove` hears where the item ends up either way, as `moved()` takes it.
 * @param {(from: number, to: number) => void} onMove
 * @param {{
 *   count: number, axis?: "x" | "y", grip?: boolean, disabled?: boolean, before?: boolean,
 *   canDrop?: ((from: number, at: number) => boolean) | null,
 *   onLift?: ((event: DragEvent, at: number) => void) | null,
 * }} options
 */
export function useReorder(onMove, { count, axis = "y", grip = false, disabled = false, before = false, canDrop = null, onLift = null }) {
  const [held, setHeld] = useState(/** @type {number | null} */ (null));
  const [over, setOver] = useState(/** @type {number | null} */ (null));
  // With a grip: the item a press on its grip made draggable, until the drag ends.
  const [armed, setArmed] = useState(/** @type {number | null} */ (null));
  const end = () => { setHeld(null); setOver(null); setArmed(null); };
  // Where an item dropped on `at` ends up, and whether it may go there at all.
  const landing = (/** @type {number} */ from, /** @type {number} */ at) => (before && at > from ? at - 1 : at);
  const lands = (/** @type {number} */ from, /** @type {number} */ at) =>
    from !== at && landing(from, at) !== from && (!canDrop || canDrop(from, at));
  // A place earlier or later by the keys, as a drop there would be.
  const step = (/** @type {number} */ at, /** @type {number} */ to) => {
    if (to < 0 || to >= count || (canDrop && !canDrop(at, before && to > at ? to + 1 : to))) return false;
    onMove(at, to);
    return true;
  };
  const keys = (/** @type {number} */ at) => handle("lists", {
    earlier: () => step(at, at - 1),
    later: () => step(at, at + 1),
  });
  /** @param {number} at @returns {ReorderItem} */
  const item = (at) => {
    if (disabled) return { className: "", props: {}, grip: {} };
    const side = over === at && held !== null && lands(held, at) ? (before || held > at ? "before" : "after") : null;
    const className = " reorder-item" + (held === at ? " held" : "") + (side ? ` drop-${side} on-${axis}` : "");
    const moves = at < count;
    return {
      className,
      props: {
        draggable: !moves ? "false" : grip ? (armed === at ? "true" : "false") : "true",
        onDragStart: (/** @type {DragEvent} */ e) => {
          if (!moves || (grip && armed !== at)) { e.preventDefault(); return; }
          if (e.dataTransfer) { e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", String(at)); }
          if (onLift) onLift(e, at);
          setHeld(at);
          setOver(at);
        },
        onDragOver: (/** @type {DragEvent} */ e) => {
          if (held === null || (held !== at && !lands(held, at))) return;
          e.preventDefault();
          if (over !== at) setOver(at);
        },
        onDrop: (/** @type {DragEvent} */ e) => {
          if (held === null) return;
          e.preventDefault();
          if (lands(held, at)) onMove(held, landing(held, at));
          end();
        },
        onDragEnd: end,
        onKeyDown: (/** @type {KeyboardEvent} */ e) => {
          // A field's own alt+arrows stay the field's.
          if (!e.altKey || isTyping(e)) return;
          const element = e.currentTarget instanceof HTMLElement ? e.currentTarget : null;
          if (keys(at)(e, e.key.toLowerCase())) {
            e.preventDefault();
            e.stopPropagation();
            // The item moved with its key; it keeps the focus where it now stands.
            const focused = document.activeElement;
            requestAnimationFrame(() => { if (focused instanceof HTMLElement && element?.contains(focused)) focused.focus(); });
          }
        },
      },
      grip: grip
        ? { onPointerDown: () => setArmed(at), onPointerUp: () => held === null && setArmed(null) }
        : {},
    };
  };
  return { item, held, over };
}

/**
 * The grip a row is held by: the level list's dots, one rule for every list.
 * @param {{ title?: string, grip?: Record<string, any> }} props
 */
export function Grip({ title, grip = {} }) {
  return html`<span class="reorder-grip" aria-hidden="true" title=${title || t("drag to reorder")} ...${grip}>
    <${IconGrip} size="xs" /></span>`;
}

/**
 * A list whose rows drag into another order by their grips. `renderItem(item, at)` draws a row's
 * own content after its grip; `children` come after the rows, inside the list, and do not move
 * (a "+ new" row). `role` and `itemRole` let a listbox of options keep its roles. Fewer than two
 * rows draw no grip.
 * @template T
 * @param {{
 *   items: T[],
 *   keyOf: (item: T) => string,
 *   onMove: (from: number, to: number) => void,
 *   renderItem: (item: T, at: number) => any,
 *   label: string,
 *   className?: string,
 *   itemClass?: (item: T, at: number) => string,
 *   role?: string,
 *   itemRole?: string,
 *   children?: any,
 * }} props
 */
export function ReorderList({ items, keyOf, onMove, renderItem, label, className = "", itemClass, role = "list", itemRole = "listitem", children }) {
  const reorder = useReorder(onMove, { count: items.length, grip: true, disabled: items.length < 2 });
  return html`<div class=${"reorder-list" + (className ? " " + className : "")} role=${role} aria-label=${label}>
    ${items.map((item, at) => {
      const it = reorder.item(at);
      return html`<div key=${keyOf(item)} role=${itemRole}
          class=${"reorder-row" + it.className + (itemClass ? " " + itemClass(item, at) : "")} ...${it.props}>
        ${items.length > 1 && html`<${Grip} grip=${it.grip} />`}
        ${renderItem(item, at)}
      </div>`;
    })}
    ${children}
  </div>`;
}
