// Things put in another order by dragging, the one way every list does it (sheet canvas
// 2026-11-03, O1): a row is held by its grip (a strip of tiles by the whole tile), the one held
// fades, an accent line marks where it lands, and alt+arrow moves the focused one a place, for
// the keyboard. `onMove(from, to)` takes places in the order shown, as lib/collections' moved().
//
//   const reorder = useReorder((from, to) => setRows(moved(rows, from, to)), { count: rows.length, axis: "x" });
//   const it = reorder.item(at);
//   <div class={"tile" + it.className} {...it.props}>…</div>
//
//   <ReorderList items={sets} keyOf={(s) => s.name} onMove={move} label="sets on this sheet"
//     renderItem={(set, at) => …} />

import type { AriaRole, JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { defineKeys, handle } from "../lib/keymap.js";
import { isTyping } from "../lib/keys.js";
import { t, w } from "../lib/i18n.js";
import { IconGrip } from "./icons.js";
import { classes } from "../lib/format.js";

// Heard on the item that has the focus (or holds it), never on the page.
defineKeys("lists", {
  earlier: { keys: ["alt+arrowup", "alt+arrowleft"], label: w("move it a place earlier") },
  later: { keys: ["alt+arrowdown", "alt+arrowright"], label: w("move it a place later") },
});

// What an item spreads: its classes (appended to its own), its drag and key handlers (`props`,
// on the item), and the handlers its grip takes (`grip`). Both are spread onto elements, of
// whatever kind the caller draws, so they stay loosely typed.
export type ReorderItem = {
  className: string;
  props: Record<string, any>;
  grip: Record<string, any>;
};

export type Reorder = {
  item: (at: number) => ReorderItem;
  held: number | null;
  over: number | null;
};

type ReorderOptions = {
  count: number;
  axis?: "x" | "y";
  grip?: boolean;
  disabled?: boolean;
  before?: boolean;
  canDrop?: ((from: number, at: number) => boolean) | null;
  onLift?: ((event: DragEvent, at: number) => void) | null;
};

// One drag's state, as an item's drag handlers read it.
type Drag = {
  held: number | null;
  over: number | null;
  armed: number | null;
  isGrip: boolean;
  lands: (from: number, at: number) => boolean;
  landing: (from: number, at: number) => number;
  onLift: ((event: DragEvent, at: number) => void) | null;
  onMove: (from: number, to: number) => void;
  lift: (at: number) => void;
  hover: (at: number) => void;
  end: () => void;
};

// The drag handlers of the item at `at`; one that cannot move (the place after the last) only
// takes drops.
function dragProps(at: number, isMovable: boolean, drag: Drag): Record<string, any> {
  const { held, over, armed, isGrip, lands } = drag;
  return {
    draggable: !isMovable ? "false" : isGrip ? (armed === at ? "true" : "false") : "true",
    onDragStart: (event: DragEvent) => {
      if (!isMovable || (isGrip && armed !== at)) {
        event.preventDefault();
        return;
      }
      if (event.dataTransfer) {
        event.dataTransfer.effectAllowed = "move";
        event.dataTransfer.setData("text/plain", String(at));
      }
      if (drag.onLift) drag.onLift(event, at);
      drag.lift(at);
    },
    onDragOver: (event: DragEvent) => {
      if (held === null || (held !== at && !lands(held, at))) return;
      event.preventDefault();
      if (over !== at) drag.hover(at);
    },
    onDrop: (event: DragEvent) => {
      if (held === null) return;
      event.preventDefault();
      if (lands(held, at)) drag.onMove(held, drag.landing(held, at));
      drag.end();
    },
    onDragEnd: drag.end,
  };
}

// alt+arrow on the item at `at`: `step(at, to)` moves it a place, as a drop there would, and
// answers whether it did. The item keeps the focus where it now stands.
function reorderKeyDown(at: number, step: (at: number, to: number) => boolean) {
  return (event: KeyboardEvent) => {
    // A field's own alt+arrows stay the field's.
    if (!event.altKey || isTyping(event)) return;
    const element = event.currentTarget instanceof HTMLElement ? event.currentTarget : null;
    const isMoved = handle("lists", {
      earlier: () => step(at, at - 1),
      later: () => step(at, at + 1),
    })(event, event.key.toLowerCase());
    if (!isMoved) return;
    event.preventDefault();
    event.stopPropagation();
    const focused = document.activeElement;
    requestAnimationFrame(() => {
      if (focused instanceof HTMLElement && element?.contains(focused)) focused.focus();
    });
  };
}

// `axis` "y" draws the line above or below the target, "x" before or after it. With `grip`, an
// item drags only from the element `item(at).grip` is spread on (a row with fields in it); else
// the whole item drags. `count` is how many there are (alt+arrow stops at the last); `disabled`
// leaves every item where it is.
//
// `before` drops an item *before* the one it lands on, wherever that one sits (the sheet's cells,
// in a grid or packed by size, sheet canvas F2a): the line is always on its near side, and
// `item(count)` is a place after the last that takes a drop but does not drag. `canDrop(from,
// at)` turns a place away (no line, no drop); `onLift(event, at)` hears a drag start, to give it
// a picture of its own. `onMove` hears where the item ends up either way, as `moved()` takes it.
export function useReorder(
  onMove: (from: number, to: number) => void,
  { count, axis = "y", grip = false, disabled = false, before = false, canDrop = null, onLift = null }: ReorderOptions,
): Reorder {
  const [held, setHeld] = useState<number | null>(null);
  const [over, setOver] = useState<number | null>(null);
  // With a grip: the item a press on its grip made draggable, until the drag ends.
  const [armed, setArmed] = useState<number | null>(null);
  const end = () => {
    setHeld(null);
    setOver(null);
    setArmed(null);
  };
  // Where an item dropped on `at` ends up, and whether it may go there at all.
  const landing = (from: number, at: number) => (before && at > from ? at - 1 : at);
  const lands = (from: number, at: number) =>
    from !== at && landing(from, at) !== from && (!canDrop || canDrop(from, at));
  // A place earlier or later by the keys, as a drop there would be.
  const step = (at: number, to: number) => {
    if (to < 0 || to >= count || (canDrop && !canDrop(at, before && to > at ? to + 1 : to))) return false;
    onMove(at, to);
    return true;
  };
  const lift = (at: number) => {
    setHeld(at);
    setOver(at);
  };
  const drag: Drag = { held, over, armed, isGrip: grip, lands, landing, onLift, onMove, lift, hover: setOver, end };
  const item = (at: number): ReorderItem => {
    if (disabled) return { className: "", props: {}, grip: {} };
    const side = over === at && held !== null && lands(held, at) ? (before || held > at ? "before" : "after") : null;
    return {
      className: " reorder-item" + (held === at ? " held" : "") + (side ? ` drop-${side} on-${axis}` : ""),
      props: { ...dragProps(at, at < count, drag), onKeyDown: reorderKeyDown(at, step) },
      grip: grip ? { onPointerDown: () => setArmed(at), onPointerUp: () => held === null && setArmed(null) } : {},
    };
  };
  return { item, held, over };
}

type GripProps = {
  title?: string;
  grip?: ReorderItem["grip"];
};

// The grip a row is held by: the level list's dots, one rule for every list.
export function Grip({ title, grip = {} }: GripProps): JSX.Element {
  return (
    <span class="reorder-grip" aria-hidden="true" title={title || t("drag to reorder")} {...grip}>
      <IconGrip size="xs" />
    </span>
  );
}

type ReorderListProps<T> = {
  items: T[];
  keyOf: (item: T) => string;
  onMove: (from: number, to: number) => void;
  renderItem: (item: T, at: number) => Children;
  label: string;
  className?: string;
  itemClass?: (item: T, at: number) => string;
  role?: AriaRole;
  itemRole?: AriaRole;
  children?: Children;
};

// A list whose rows drag into another order by their grips. `renderItem(item, at)` draws a row's
// own content after its grip; `children` come after the rows, inside the list, and do not move
// (a "+ new" row). `role` and `itemRole` let a listbox of options keep its roles. Fewer than two
// rows draw no grip.
export function ReorderList<T>({
  items,
  keyOf,
  onMove,
  renderItem,
  label,
  className = "",
  itemClass,
  role = "list",
  itemRole = "listitem",
  children,
}: ReorderListProps<T>): JSX.Element {
  const reorder = useReorder(onMove, { count: items.length, grip: true, disabled: items.length < 2 });
  return (
    <div class={classes("reorder-list", className)} role={role} aria-label={label}>
      {items.map((item, at) => {
        const it = reorder.item(at);
        return (
          <div
            key={keyOf(item)}
            role={itemRole}
            class={"reorder-row" + it.className + (itemClass ? " " + itemClass(item, at) : "")}
            {...it.props}
          >
            {items.length > 1 && <Grip grip={it.grip} />}
            {renderItem(item, at)}
          </div>
        );
      })}
      {children}
    </div>
  );
}
