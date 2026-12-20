// Lists of actions rather than values: MenuButton (under a button), SplitButton (a main action and
// a menu of other ways) and ContextMenu (at the pointer, in ui/menus_context.tsx). This module is
// the one the page imports.

import type { ComponentChildren, ComponentType, JSX, RefObject } from "preact";
import { useRef, useState } from "../vendor/hooks.module.js";
import { classes } from "../lib/format.js";
import { useFocusInAndBack } from "./focus_back.js";
import { IconChevronDown } from "./icons.js";
import { nextId, optionId, useAnchoredList, useScrollToHighlight } from "./anchored_list.js";
import type { ListStyle } from "./anchored_list.js";
import { actionsOf, firstEnabled, MenuRow, menuRows, staysOpen, steppedTo } from "./menus_list.js";
import type { MenuAction } from "./menus_list.js";

export { ContextMenu } from "./menus_context.js";
export { findItem } from "./menus_list.js";
export type { MenuAction } from "./menus_list.js";

// A menu's rows as a host builds them, with the holes a condition left (false, null, ""), kept
// without the holes and with no divider first, last or twice in a row.
export function tidyMenu<R>(items: ReadonlyArray<R | "divider" | false | null | undefined | "" | 0>): (R | "divider")[] {
  const out: (R | "divider")[] = [];
  for (const item of items) {
    if (!item) continue;
    if (item === "divider" && (!out.length || out[out.length - 1] === "divider")) continue;
    out.push(item);
  }
  while (out[out.length - 1] === "divider") out.pop();
  return out;
}

// MenuButton's open state, its highlighted row and its keys.
function useMenuButton(items: ReadonlyArray<MenuItem>, onPick: (id: string) => void, isDisabled: boolean) {
  const [isOpen, setOpen] = useState(false);
  const [highlight, setHighlight] = useState(0);
  const boxRef = useRef<HTMLButtonElement | null>(null);
  const actions = actionsOf(items);
  const close = (refocus: boolean) => {
    setOpen(false);
    if (refocus && boxRef.current) boxRef.current.focus();
  };
  // Opens on the item used last (not a ticked row: `on` says ticked there), else the first that can be picked.
  const show = () => {
    const last = actions.findIndex((action) => action.on && !action.check && !action.disabled);
    setHighlight(last >= 0 ? last : firstEnabled(actions));
    setOpen(true);
  };
  const pick = (item: MenuAction) => {
    if (item.disabled) return;
    if (!staysOpen(item)) close(true);
    onPick(item.id);
  };
  const handleKeyDown = (event: KeyboardEvent) => {
    if (isDisabled) return;
    const next = steppedTo(event.key, actions, highlight);
    if (event.key === "ArrowDown" || event.key === "ArrowUp" || (isOpen && next !== null)) {
      event.preventDefault();
      if (!isOpen) return show();
      if (next !== null) setHighlight(next);
    } else if ((event.key === "Enter" || event.key === " ") && isOpen) {
      event.preventDefault();
      if (actions[highlight]) pick(actions[highlight]);
    } else if (event.key === "Escape" && isOpen) {
      event.preventDefault();
      event.stopPropagation();
      close(true);
    } else if (event.key === "Tab" && isOpen) {
      close(false);
    }
  };
  return { isOpen, highlight, setHighlight, boxRef, show, close, pick, handleKeyDown };
}

type MenuButtonListProps = {
  id: string;
  listRef: RefObject<HTMLDivElement | null>;
  style: ListStyle;
  label: string | undefined;
  head: ComponentChildren;
  items: ReadonlyArray<MenuItem>;
  highlight: number;
  onHighlight: (at: number) => void;
  onPick: (item: MenuAction) => void;
};

// The open list takes the focus (a menu button's pattern) and names its lit row; it gives the
// focus back to the trigger when closed by Escape or a pick.
function MenuButtonList({ id, listRef, style, label, head, items, highlight, onHighlight, onPick }: MenuButtonListProps): JSX.Element {
  useFocusInAndBack(listRef, true);
  return (
    <div class="dd-list" ref={listRef} id={id} style={style} tabindex={-1} role="menu" aria-label={label}
      aria-activedescendant={actionsOf(items).length ? optionId(id, highlight) : undefined}>
      {head && <div class="ctx-head">{head}</div>}
      {menuRows(items, "d", (item, place) => (
        <MenuRow key={item.id} id={optionId(id, place)} item={item} isLit={place === highlight}
          onHover={() => place !== highlight && onHighlight(place)} onPick={() => onPick(item)} />
      ))}
    </div>
  );
}

// A menu's list is as wide under its button as at the pointer (style.css `.dd-list[role=menu]`):
// not the trigger's width, which an icon button would make too narrow.
const MENU_WIDEST = 320;
const menuWidth = ({ minWidth: _triggerWidth, ...placed }: ListStyle): ListStyle => placed;

// A button that opens a list of actions (not a value to choose, which is SelectBox): the set
// bar's "+ import…" and "this set". An item is { id, label, desc, danger, disabled, mark, icon, on }
// or "divider"; `mark` is a short tag drawn before the label and `on` ticks the item that was
// used last, which is where the list opens. `onPick(id)` hears the chosen one. Placed, closed
// and keyed like SelectBox. With `icon` the trigger is a bare icon button (named by `label`,
// which is then only for assistive technology) instead of a tonal one; `caret` draws a chevron
// after the label, for a menu named in words ("this set", "+ add"). An item with `check` is a
// tick row (a *show…* menu's parts, assets canvas 2026-10-31, 7A): a box before its label, ticked
// while `on`, and picking it leaves the list open, so several can be changed in one go. Items that
// share a `group` are headed by it (`.dd-group`, as a SelectBox's groups): "make from this picture".
// `name` names a worded trigger for assistive technology when its words are shared with another
// menu on the page (a character's head *make ▾* beside her portrait's). `head` is drawn above the
// items, as a ContextMenu's is (what the menu is about: the experimental badge's), and `look`
// replaces the trigger's tonal-button classes with the caller's own (the badge, the board's
// dashed hand-off); the button still opens and closes its list. The open list holds the focus and
// names its lit row (aria-activedescendant), as a ContextMenu does.
type MenuButtonProps = {
  label: Children;
  title?: string;
  name?: string;
  items: ReadonlyArray<MenuItem>;
  onPick: (id: string) => void;
  disabled?: boolean;
  className?: string;
  icon?: ComponentChildren;
  caret?: boolean;
  head?: ComponentChildren;
  look?: string;
};

export function MenuButton({
  label, title, name, items, onPick, disabled = false, className = "", icon = null, caret = false, head = null, look,
}: MenuButtonProps): JSX.Element {
  const menu = useMenuButton(items, onPick, disabled);
  const [id] = useState(() => nextId("dd-menu"));
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const listRef = useRef<HTMLDivElement | null>(null);
  const style = menuWidth(useAnchoredList(menu.boxRef, listRef, menu.isOpen, MENU_WIDEST));
  useScrollToHighlight(listRef, menu.isOpen, menu.highlight);
  const handleFocusOut = (event: FocusEvent) => {
    if (menu.isOpen && !(wrapRef.current && wrapRef.current.contains(event.relatedTarget as Node | null))) menu.close(false);
  };
  return (
    <div class={classes("dd menu-btn", className)} ref={wrapRef} onKeyDown={menu.handleKeyDown} onFocusOut={handleFocusOut}>
      <button type="button" ref={menu.boxRef} class={classes(look ?? (icon ? "icon-btn" : "btn tonal small"), menu.isOpen && "open")}
        disabled={disabled} title={title} aria-haspopup="menu" aria-expanded={menu.isOpen} aria-controls={id}
        aria-label={icon ? (label as string) : name}
        onClick={() => (menu.isOpen ? menu.close(false) : menu.show())}>{icon || label}{!icon && caret && <IconChevronDown size="sm" />}</button>
      {menu.isOpen && (
        <MenuButtonList id={id} listRef={listRef} style={style} label={typeof label === "string" ? label : name ?? title} head={head} items={items}
          highlight={menu.highlight} onHighlight={menu.setHighlight} onPick={menu.pick} />
      )}
    </div>
  );
}

// A button with a main action and, joined to it, a caret that opens other ways (prompts canvas
// 2026-10-31, P1B2): the prompts step's write button says what it does ("add 8") and its menu
// changes which way it goes (add, refill culled, replace all). `label` is the main button's
// words and `onClick` its action; `menuLabel` names the caret, `items` and `onPick` are
// MenuButton's (the item `on` is the way chosen now). `filled` makes the main button the view's
// one filled button (`danger` red for a way that throws work away); otherwise both are tonal.
// `stacked` sets the main button's words over a small line (edit's saves). `Menu` draws the caret
// in place of this MenuButton: a sprite-workbench page hands the host's, in its island
// (stages/build/build_host.tsx), so the page's scoped stylesheet leaves the menu as it is elsewhere.
type SplitButtonProps = {
  label: Children;
  onClick: () => void;
  menuLabel: string;
  items: ReadonlyArray<MenuItem>;
  onPick: (id: string) => void;
  disabled?: boolean;
  menuDisabled?: boolean;
  filled?: boolean;
  danger?: boolean;
  stacked?: boolean;
  title?: string;
  className?: string;
  Menu?: ComponentType<Pick<MenuButtonProps, "items" | "onPick" | "disabled" | "icon"> & { label: string }>;
};

export function SplitButton({
  label, onClick, menuLabel, items, onPick, disabled = false, menuDisabled = false, filled = false, danger = false, stacked = false,
  title, className = "", Menu = MenuButton,
}: SplitButtonProps): JSX.Element {
  const look = filled ? "filled" : "tonal";
  return (
    <span class={classes("split split-btn", look, danger && "danger", className)}>
      <button type="button" class={classes("btn", look, danger && "danger", stacked && "stacked")} disabled={disabled} title={title}
        onClick={onClick}>{label}</button>
      <Menu label={menuLabel} icon={<IconChevronDown size="md" />} disabled={menuDisabled}
        items={items} onPick={onPick} />
    </span>
  );
}
