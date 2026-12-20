// What MenuButton and ContextMenu (ui/menus.tsx) share about a list of actions: the rows that can
// be picked (dividers left out), stepping the highlight past disabled ones, finding an item, and
// drawing them: one `MenuRow` and one `menuRows` loop, so an item looks and says the same under a
// ⋯ button as at the pointer.

import type { JSX } from "preact";
import { IconCheck, IconChevronRight } from "./icons.js";

export type MenuAction = Exclude<MenuItem, "divider">;

// The rows that can be highlighted, in order: every item but the dividers.
export function actionsOf(items: ReadonlyArray<MenuItem>): MenuAction[] {
  return items.filter((item): item is MenuAction => item !== "divider");
}

// The head a row opens its group with: its `group`, when the action before it has another (or none).
export function groupHead(actions: ReadonlyArray<MenuAction>, place: number): string | null {
  const group = actions[place]?.group;
  return group && (place === 0 || actions[place - 1].group !== group) ? group : null;
}

// The next row from `from`, `by` places on (1 down, -1 up), wrapping round and skipping disabled
// ones; null when every row is disabled.
export function nextEnabled(actions: ReadonlyArray<MenuAction>, from: number, by: number): number | null {
  let at = from;
  for (let tries = 0; tries < actions.length; tries++) {
    at = (at + by + actions.length) % actions.length;
    if (!actions[at].disabled) return at;
  }
  return null;
}

// The first row that can be picked, or 0.
export function firstEnabled(actions: ReadonlyArray<MenuAction>): number {
  return Math.max(0, actions.findIndex((action) => !action.disabled));
}

// Where a key moves a menu's highlight from `from`: ↓ ↑ to the next row that can be picked
// (wrapping round), Home and End to the first and the last; null for any other key, or when
// every row is disabled. MenuButton's and ContextMenu's lists step alike.
export function steppedTo(key: string, actions: ReadonlyArray<MenuAction>, from: number): number | null {
  if (key === "ArrowDown" || key === "ArrowUp") return nextEnabled(actions, from, key === "ArrowDown" ? 1 : -1);
  if (key === "Home") return nextEnabled(actions, -1, 1);
  if (key === "End") return nextEnabled(actions, 0, -1);
  return null;
}

// Whether a menu keeps its list open once `item` is picked: a tick row does, so several can be
// changed in one go, under a button or at the pointer.
export const staysOpen = (item: MenuAction): boolean => !!item.check;

// The item called `id` among `items` and their submenus, or null: what a ContextMenu's onPick names.
export function findItem(items: ReadonlyArray<MenuItem>, id: string): MenuAction | null {
  for (const item of items) {
    if (item === "divider") continue;
    if (item.id === id) return item;
    const inner = item.items ? findItem(item.items, id) : null;
    if (inner) return inner;
  }
  return null;
}

// The id of a list's place-th row, for the aria-activedescendant of what holds the focus.
export const rowId = (listId: string, place: number): string => `${listId}-${place}`;

// Rows for `items`, dividers between and a head over each group; `rowFor(item, place)` draws the
// place-th action.
export function menuRows(items: ReadonlyArray<MenuItem>, keyPrefix: string, rowFor: (item: MenuAction, place: number) => JSX.Element) {
  let place = -1;
  const actions = actionsOf(items);
  return items.map((item, at) => {
    if (item === "divider") return <div key={keyPrefix + at} class="dd-divider" role="separator"></div>;
    const head = groupHead(actions, ++place);
    return [head && <div key={keyPrefix + "g:" + head} class="dd-group" role="presentation">{head}</div>, rowFor(item, place)];
  });
}

const rowClass = (item: MenuAction, isLit: boolean): string =>
  "dd-opt" + (item.desc ? " two" : "") + (item.check ? " check" : "") + (isLit ? " dd-hi" : "")
  + (item.danger ? " danger" : "") + (item.disabled ? " off" : "");

type MenuRowProps = {
  item: MenuAction;
  id: string;
  isLit: boolean;
  isSubOpen?: boolean;
  onHover: () => void;
  onPick: () => void;
};

// One action: a tick box first for a `check` row, its mark and icon, its label, a tick for the
// one `on` (used last), its `key` and a submenu's chevron at the right, its `desc` on a second
// line and its `title` as a tooltip.
export function MenuRow({ item, id, isLit, isSubOpen = false, onHover, onPick }: MenuRowProps): JSX.Element {
  return (
    <div id={id} data-item={item.id} role={item.check ? "menuitemcheckbox" : "menuitem"} aria-disabled={!!item.disabled}
      aria-checked={item.check ? !!item.on : undefined} title={item.title}
      aria-haspopup={item.items ? "menu" : undefined} aria-expanded={item.items ? isSubOpen : undefined}
      class={rowClass(item, isLit)} onMouseMove={() => !item.disabled && onHover()}
      onMouseDown={(event) => { event.preventDefault(); if (event.button === 0) onPick(); }}>
      <span class="dd-main">
        {item.check && <span class={"dd-tick" + (item.on ? " on" : "")} aria-hidden="true">{item.on && <IconCheck size="xs" />}</span>}
        {item.mark && <span class="dd-mark" aria-hidden="true">{item.mark}</span>}
        {item.icon && <span class="dd-icon" aria-hidden="true">{item.icon}</span>}
        <span class="dd-label">{item.label}</span>
        {item.on && !item.check && <span class="dd-check"><IconCheck size="sm" /></span>}
        {item.key && <span class="ctx-key">{item.key}</span>}
        {item.items && <span class="ctx-key ctx-more" aria-hidden="true"><IconChevronRight size="sm" /></span>}
      </span>
      {item.desc && <span class="dd-detail">{item.desc}</span>}
    </div>
  );
}
