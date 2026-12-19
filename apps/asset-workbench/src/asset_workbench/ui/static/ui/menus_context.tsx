// MenuButton's list opened at the pointer instead of under a button: a right-click's. `at` is the
// press in the window ({ x, y }); items are MenuButton's, plus `key`, the shortcut drawn at the
// right, and `on`, a tick. An item's `desc` is a second line under its label, as in MenuButton,
// so the label is never cut short for it; items sharing a `group` are headed by it. `head` is drawn above them (what the menu is about). The
// list takes the focus as it opens and moves away from the window's edges; Esc, a press outside
// it, the person scrolling the page or another window closes it, and `onClose` hears that as it hears a pick.
//
// An item with `items` is a submenu (`ctx-sub`): it opens beside its row when the pointer rests on
// the row, or on → or Enter; ← or Esc goes back to the menu. Imported through ui/menus.js.

import type { ComponentChildren, JSX, RefObject } from "preact";
import { useEffect, useLayoutEffect, useRef, useState } from "../vendor/hooks.module.js";
import { IconCheck, IconChevronRight } from "./icons.js";
import { EDGE, useScrollToHighlight } from "./anchored_list.js";
import type { ListStyle } from "./anchored_list.js";
import { actionsOf, firstEnabled, groupHead, nextEnabled } from "./menus_list.js";
import type { MenuAction } from "./menus_list.js";

type Point = { x: number; y: number };
// The row a submenu opened from, where it was on screen.
type OpenSub = { id: string; left: number; right: number; top: number };

// The menu at the press, moved in from the window's right and bottom edges.
function placeAtPress(list: HTMLElement, at: Point): ListStyle {
  const windowHeight = window.innerHeight;
  const width = list.offsetWidth;
  const height = Math.min(list.offsetHeight, windowHeight - 2 * EDGE);
  const left = at.x + width + EDGE > window.innerWidth ? Math.max(EDGE, at.x - width) : at.x;
  const top = at.y + height + EDGE > windowHeight ? Math.max(EDGE, Math.min(at.y, windowHeight - EDGE) - height) : at.y;
  return { left: `${left}px`, top: `${top}px`, maxHeight: `${windowHeight - 2 * EDGE}px` };
}

// A submenu beside its row, on the left of the menu when the window has no room on the right.
function placeBesideRow(list: HTMLElement, sub: OpenSub): ListStyle {
  const windowHeight = window.innerHeight;
  const width = list.offsetWidth;
  const height = Math.min(list.offsetHeight, windowHeight - 2 * EDGE);
  const left = sub.right + width + EDGE > window.innerWidth ? Math.max(EDGE, sub.left - width) : sub.right;
  const top = Math.max(EDGE, Math.min(sub.top - 5, windowHeight - EDGE - height));
  return { left: `${left}px`, top: `${top}px`, maxHeight: `${windowHeight - 2 * EDGE}px` };
}

// How far (px) what was pressed may move under the menu before a scroll has taken it away.
const DRIFT = 4;

// What was pressed at `at` (under the menu, which opened there), and where it is now; null when
// nothing is.
function pressedAt(list: HTMLElement | null, at: Point): Element | null {
  return document.elementsFromPoint(at.x, at.y).find((element) => !list || !list.contains(element)) ?? null;
}

const hasDrifted = (element: Element, was: DOMRect): boolean => {
  const now = element.getBoundingClientRect();
  return Math.abs(now.left - was.left) > DRIFT || Math.abs(now.top - was.top) > DRIFT;
};

// `onClose` on a press outside the list, a resize, the window losing focus, a wheel or a touch
// drag outside it, or a scroll that takes what was pressed away from under it. A scroll of the
// list itself (a long menu arrowed through) keeps it, and so does one that leaves the pressed
// thing where it was, however late it comes: the page settling as the menu opens (a strip
// bringing its tile into view) is not the person scrolling away from it.
function useCloseAway(listRef: RefObject<HTMLElement | null>, at: Point, onClose: () => void): void {
  const live = useRef(onClose);
  live.current = onClose;
  useEffect(() => {
    const pressed = pressedAt(listRef.current, at);
    const was = pressed?.getBoundingClientRect();
    const isInside = (event: Event) => !!listRef.current && listRef.current.contains(event.target as Node | null);
    const away = (event: Event) => { if (!isInside(event)) live.current(); };
    const isMoved = () => !pressed || !was || !pressed.isConnected || hasDrifted(pressed, was);
    const scrolled = (event: Event) => { if (!isInside(event) && isMoved()) live.current(); };
    const gone = () => live.current();
    const listens: [string, (event: Event) => void, boolean][] = [
      ["pointerdown", away, true], ["wheel", away, true], ["touchmove", away, true],
      ["scroll", scrolled, true], ["resize", gone, false], ["blur", gone, false],
    ];
    for (const [kind, on, isCapture] of listens) window.addEventListener(kind, on, isCapture);
    return () => {
      for (const [kind, on, isCapture] of listens) window.removeEventListener(kind, on, isCapture);
    };
  }, []);
}

// The open submenu, if any, and its highlight: -1 until the pointer or the keys are in it.
function useSubmenu(listRef: RefObject<HTMLElement | null>, actions: MenuAction[]) {
  const [sub, setSub] = useState<OpenSub | null>(null);
  const [subHighlight, setSubHighlight] = useState(-1);
  const [subStyle, setSubStyle] = useState<ListStyle>({ opacity: 0 });
  const subRef = useRef<HTMLDivElement | null>(null);
  const parent = sub ? actions.find((action) => action.id === sub.id) : undefined;
  const subActions = actionsOf(parent && parent.items ? parent.items : []);
  const openSub = (item: MenuAction, isKeyed: boolean) => {
    const row = listRef.current && listRef.current.querySelector(`[data-item="${item.id}"]`);
    if (!row || item.disabled) return;
    const box = row.getBoundingClientRect();
    setSub({ id: item.id, left: box.left, right: box.right, top: box.top });
    setSubHighlight(isKeyed ? firstEnabled(actionsOf(item.items || [])) : -1);
  };
  const closeSub = () => { setSub(null); setSubHighlight(-1); };
  useLayoutEffect(() => {
    if (sub && subRef.current) setSubStyle(placeBesideRow(subRef.current, sub));
  }, [sub && sub.id, sub && sub.top]);
  return { sub, parent, subActions, subHighlight, setSubHighlight, subStyle, subRef, openSub, closeSub };
}

type Submenu = ReturnType<typeof useSubmenu>;

// The menu's keys. Every key stops here, so the page under the menu does not act on it as well.
function contextKeyHandler(
  actions: MenuAction[], highlight: number, setHighlight: (at: number) => void, submenu: Submenu,
  pick: (item: MenuAction) => void, onClose: () => void,
) {
  const { sub, subActions, subHighlight } = submenu;
  return (event: KeyboardEvent) => {
    event.stopPropagation();
    const isInSub = !!sub && subHighlight >= 0;
    const isAction = event.key === "Enter" || event.key === " ";
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      const by = event.key === "ArrowDown" ? 1 : -1;
      const next = nextEnabled(isInSub ? subActions : actions, isInSub ? subHighlight : highlight, by);
      if (!isInSub) submenu.closeSub();
      if (next !== null) (isInSub ? submenu.setSubHighlight : setHighlight)(next);
    } else if (event.key === "ArrowRight" && !isInSub) {
      if (actions[highlight] && actions[highlight].items) submenu.openSub(actions[highlight], true);
    } else if ((event.key === "ArrowLeft" || event.key === "Escape") && sub) {
      submenu.closeSub();
    } else if (isAction) {
      const item = isInSub ? subActions[subHighlight] : actions[highlight];
      if (item) pick(item);
    } else if (event.key === "Escape" || event.key === "Tab") {
      onClose();
    } else {
      return;
    }
    event.preventDefault();
  };
}

type ContextRowProps = {
  item: MenuAction;
  isLit: boolean;
  isSubOpen: boolean;
  onHover: () => void;
  onPick: () => void;
};

// One row of the menu or of a submenu.
function ContextRow({ item, isLit, isSubOpen, onHover, onPick }: ContextRowProps): JSX.Element {
  return (
    <div data-item={item.id} role="menuitem" aria-disabled={!!item.disabled} title={item.title}
      aria-haspopup={item.items ? "menu" : undefined} aria-expanded={item.items ? isSubOpen : undefined}
      class={"dd-opt" + (item.desc ? " two" : "") + (isLit ? " dd-hi" : "") + (item.danger ? " danger" : "") + (item.disabled ? " off" : "")}
      onMouseMove={() => !item.disabled && onHover()}
      onMouseDown={(event) => { event.preventDefault(); if (event.button === 0) onPick(); }}>
      <span class="dd-main">
        {item.icon && <span class="dd-icon" aria-hidden="true">{item.icon}</span>}
        <span class="dd-label">{item.label}</span>
        {item.on && <span class="dd-check"><IconCheck size="sm" /></span>}
        {item.key && <span class="ctx-key">{item.key}</span>}
        {item.items && <span class="ctx-key ctx-more" aria-hidden="true"><IconChevronRight size="sm" /></span>}
      </span>
      {item.desc && <span class="dd-detail">{item.desc}</span>}
    </div>
  );
}

// Rows for `items`, dividers between and a head over each group; `rowFor(item, place)` draws the
// place-th action.
function rowsWithDividers(items: ReadonlyArray<MenuItem>, keyPrefix: string, rowFor: (item: MenuAction, place: number) => JSX.Element) {
  let place = -1;
  const actions = actionsOf(items);
  return items.map((item, at) => {
    if (item === "divider") return <div key={keyPrefix + at} class="dd-divider" role="separator"></div>;
    const head = groupHead(actions, ++place);
    return [head && <div key={keyPrefix + "g:" + head} class="dd-group" role="presentation">{head}</div>, rowFor(item, place)];
  });
}

type ContextMenuProps = {
  at: Point;
  label: string;
  items: ReadonlyArray<MenuItem>;
  head?: ComponentChildren;
  onPick: (id: string) => void;
  onClose: () => void;
};

export function ContextMenu({ at, label, items, head = null, onPick, onClose }: ContextMenuProps): JSX.Element {
  const listRef = useRef<HTMLDivElement | null>(null);
  const actions = actionsOf(items);
  const [highlight, setHighlight] = useState(() => firstEnabled(actions));
  const [style, setStyle] = useState<ListStyle>({ left: `${at.x}px`, top: `${at.y}px`, opacity: 0 });
  useLayoutEffect(() => {
    const list = listRef.current;
    if (!list) return;
    setStyle(placeAtPress(list, at));
    list.focus({ preventScroll: true });
  }, [at.x, at.y]);
  useCloseAway(listRef, at, onClose);
  const submenu = useSubmenu(listRef, actions);
  const { sub, parent } = submenu;
  const pick = (item: MenuAction) => {
    if (item.disabled) return;
    if (item.items) return submenu.openSub(item, true);
    onClose();
    onPick(item.id);
  };
  // The pointer on a row lights it, and opens its submenu or closes another's.
  const hoverMain = (item: MenuAction, isLit: boolean, place: number) => {
    if (!isLit) setHighlight(place);
    if (item.items) { if (!sub || sub.id !== item.id) submenu.openSub(item, false); }
    else if (sub) submenu.closeSub();
  };
  useScrollToHighlight(listRef, true, highlight);
  return (
    <div class="dd-list ctx-menu" ref={listRef} style={style} tabindex={-1} role="menu" aria-label={label}
      onKeyDown={contextKeyHandler(actions, highlight, setHighlight, submenu, pick, onClose)} onContextMenu={(event) => event.preventDefault()}>
      {head && <div class="ctx-head">{head}</div>}
      {rowsWithDividers(items, "d", (item, place) => (
        <ContextRow key={item.id} item={item} isLit={place === highlight} isSubOpen={!!sub && sub.id === item.id}
          onHover={() => hoverMain(item, place === highlight, place)} onPick={() => pick(item)} />
      ))}
      {parent && parent.items && (
        <div class="dd-list ctx-menu ctx-sub" ref={submenu.subRef} style={submenu.subStyle} role="menu"
          aria-label={typeof parent.label === "string" ? parent.label : label}>
          {rowsWithDividers(parent.items, "sd", (item, place) => (
            <ContextRow key={item.id} item={item} isLit={place === submenu.subHighlight} isSubOpen={false}
              onHover={() => place !== submenu.subHighlight && submenu.setSubHighlight(place)} onPick={() => pick(item)} />
          ))}
        </div>
      )}
    </div>
  );
}
