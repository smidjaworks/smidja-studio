// Lists of actions rather than values: MenuButton (under a button), SplitButton (a main action and
// a menu of other ways) and ContextMenu (at the pointer, in ui/menus_context.tsx). This module is
// the one the page imports.

import type { ComponentChildren, ComponentType, JSX, RefObject } from "preact";
import { useRef, useState } from "../vendor/hooks.module.js";
import { IconCheck, IconChevronDown } from "./icons.js";
import { nextId, useAnchoredList, useScrollToHighlight } from "./anchored_list.js";
import type { ListStyle } from "./anchored_list.js";
import { actionsOf, firstEnabled, groupHead, nextEnabled } from "./menus_list.js";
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
  // Opens on the item used last, else the first that can be picked.
  const show = () => {
    const last = actions.findIndex((action) => action.on && !action.disabled);
    setHighlight(last >= 0 ? last : firstEnabled(actions));
    setOpen(true);
  };
  // A tick row leaves the list open, so several can be changed in one go.
  const pick = (item: MenuAction) => {
    if (item.disabled) return;
    if (!item.check) close(true);
    onPick(item.id);
  };
  const handleKeyDown = (event: KeyboardEvent) => {
    if (isDisabled) return;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (!isOpen) return show();
      const next = nextEnabled(actions, highlight, event.key === "ArrowDown" ? 1 : -1);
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

type MenuButtonRowProps = {
  item: MenuAction;
  isLit: boolean;
  onHover: () => void;
  onPick: () => void;
};

// One action in a MenuButton's list: a tick box first for a `check` row, its mark and icon, its
// label, a tick for the one used last, and its description on a second line.
function MenuButtonRow({ item, isLit, onHover, onPick }: MenuButtonRowProps): JSX.Element {
  return (
    <div role={item.check ? "menuitemcheckbox" : "menuitem"} aria-disabled={!!item.disabled}
      aria-checked={item.check ? !!item.on : undefined}
      class={"dd-opt two" + (item.check ? " check" : "") + (isLit ? " dd-hi" : "") + (item.danger ? " danger" : "") + (item.disabled ? " off" : "")}
      onMouseMove={() => !item.disabled && !isLit && onHover()}
      onMouseDown={(event) => { event.preventDefault(); onPick(); }}>
      <span class="dd-main">
        {item.check && <span class={"dd-tick" + (item.on ? " on" : "")} aria-hidden="true">{item.on && <IconCheck size="xs" />}</span>}
        {item.mark && <span class="dd-mark" aria-hidden="true">{item.mark}</span>}
        {item.icon && <span class="dd-icon" aria-hidden="true">{item.icon}</span>}
        <span class="dd-label">{item.label}</span>
        {item.on && !item.check && <span class="dd-check"><IconCheck size="sm" /></span>}
      </span>
      {item.desc && <span class="dd-detail">{item.desc}</span>}
    </div>
  );
}

type MenuButtonListProps = {
  id: string;
  listRef: RefObject<HTMLDivElement | null>;
  style: ListStyle;
  label: string | undefined;
  items: ReadonlyArray<MenuItem>;
  highlight: number;
  onHighlight: (at: number) => void;
  onPick: (item: MenuAction) => void;
};

function MenuButtonList({ id, listRef, style, label, items, highlight, onHighlight, onPick }: MenuButtonListProps): JSX.Element {
  let place = -1;
  const actions = actionsOf(items);
  return (
    <div class="dd-list" ref={listRef} id={id} style={style} tabindex={-1} role="menu" aria-label={label}>
      {items.map((item, at) => {
        if (item === "divider") return <div key={"d" + at} class="dd-divider" role="separator"></div>;
        const mine = ++place;
        const head = groupHead(actions, mine);
        return [head && <div key={"g:" + head} class="dd-group" role="presentation">{head}</div>,
          <MenuButtonRow key={item.id} item={item} isLit={mine === highlight} onHover={() => onHighlight(mine)} onPick={() => onPick(item)} />];
      })}
    </div>
  );
}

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
// menu on the page (a character's head *make ▾* beside her portrait's).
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
};

export function MenuButton({ label, title, name, items, onPick, disabled = false, className = "", icon = null, caret = false }: MenuButtonProps): JSX.Element {
  const menu = useMenuButton(items, onPick, disabled);
  const [id] = useState(() => nextId("dd-menu"));
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const listRef = useRef<HTMLDivElement | null>(null);
  const style = useAnchoredList(menu.boxRef, listRef, menu.isOpen);
  useScrollToHighlight(listRef, menu.isOpen, menu.highlight);
  const handleFocusOut = (event: FocusEvent) => {
    if (menu.isOpen && !(wrapRef.current && wrapRef.current.contains(event.relatedTarget as Node | null))) menu.close(false);
  };
  return (
    <div class={"dd menu-btn" + (className ? " " + className : "")} ref={wrapRef} onKeyDown={menu.handleKeyDown} onFocusOut={handleFocusOut}>
      <button type="button" ref={menu.boxRef} class={(icon ? "icon-btn" : "btn tonal small") + (menu.isOpen ? " open" : "")} disabled={disabled} title={title}
        aria-haspopup="menu" aria-expanded={menu.isOpen} aria-controls={id} aria-label={icon ? (label as string) : name}
        onClick={() => (menu.isOpen ? menu.close(false) : menu.show())}>{icon || label}{!icon && caret && <IconChevronDown size="sm" />}</button>
      {menu.isOpen && (
        <MenuButtonList id={id} listRef={listRef} style={style} label={typeof label === "string" ? label : title} items={items}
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
    <span class={"split split-btn " + look + (danger ? " danger" : "") + (className ? " " + className : "")}>
      <button type="button" class={"btn " + look + (danger ? " danger" : "") + (stacked ? " stacked" : "")} disabled={disabled} title={title}
        onClick={onClick}>{label}</button>
      <Menu label={menuLabel} icon={<IconChevronDown size="md" />} disabled={menuDisabled}
        items={items} onPick={onPick} />
    </span>
  );
}
