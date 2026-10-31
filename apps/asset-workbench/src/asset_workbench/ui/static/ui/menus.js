// @ts-check
"use strict";

// Lists of actions rather than values: MenuButton (under a button) and ContextMenu (at the pointer).

import { useEffect, useLayoutEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconCheck, IconChevronDown, IconChevronRight } from "./icons.js";
import { EDGE, nextId, useAnchoredList, useScrollToHighlight } from "./anchored_list.js";

// A button that opens a list of actions (not a value to choose, which is SelectBox): the set
// bar's "+ import…" and "this set". An item is { id, label, desc, danger, disabled, mark, icon, on }
// or "divider"; `mark` is a short tag drawn before the label and `on` ticks the item that was
// used last, which is where the list opens. `onPick(id)` hears the chosen one. Placed, closed
// and keyed like SelectBox. With `icon` the trigger is a bare icon button (named by `label`,
// which is then only for assistive technology) instead of a tonal one; `caret` draws a chevron
// after the label, for a menu named in words ("this set", "+ add"). An item with `check` is a
// tick row (a *show…* menu's parts, assets canvas 2026-10-31, 7A): a box before its label, ticked
// while `on`, and picking it leaves the list open, so several can be changed in one go.
/**
 * @param {{
 *   label: Children,
 *   title?: string,
 *   items: ReadonlyArray<MenuItem>,
 *   onPick: (id: string) => void,
 *   disabled?: boolean,
 *   className?: string,
 *   icon?: any,
 *   caret?: boolean,
 * }} props
 */
export function MenuButton({ label, title, items, onPick, disabled, className = "", icon = null, caret = false }) {
  const [open, setOpen] = useState(false);
  const [hi, setHi] = useState(0);
  const [id] = useState(() => nextId("dd-menu"));
  const wrapRef = useRef(null);
  const boxRef = useRef(null);
  const listRef = useRef(null);
  const style = useAnchoredList(boxRef, listRef, open);
  const acts = items.filter((i) => i !== "divider");
  const enabled = (i) => !acts[i].disabled;
  const close = (refocus) => { setOpen(false); if (refocus && boxRef.current) boxRef.current.focus(); };
  const show = () => {
    const last = acts.findIndex((a) => a.on && !a.disabled);
    setHi(last >= 0 ? last : Math.max(0, acts.findIndex((a) => !a.disabled)));
    setOpen(true);
  };
  const pick = (item) => {
    if (item.disabled) return;
    if (!item.check) close(true);
    onPick(item.id);
  };
  const step = (by) => {
    let at = hi;
    for (let n = 0; n < acts.length; n++) {
      at = (at + by + acts.length) % acts.length;
      if (enabled(at)) return setHi(at);
    }
  };
  const keys = (e) => {
    if (disabled) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (!open) return show();
      step(e.key === "ArrowDown" ? 1 : -1);
    } else if ((e.key === "Enter" || e.key === " ") && open) {
      e.preventDefault();
      if (acts[hi]) pick(acts[hi]);
    } else if (e.key === "Escape" && open) {
      e.preventDefault();
      e.stopPropagation();
      close(true);
    } else if (e.key === "Tab" && open) {
      close(false);
    }
  };
  useScrollToHighlight(listRef, open, hi);
  let at = -1;
  return html`<div class=${"dd menu-btn" + (className ? " " + className : "")} ref=${wrapRef} onKeyDown=${keys}
      onFocusOut=${(e) => { if (open && !(wrapRef.current && wrapRef.current.contains(e.relatedTarget))) close(false); }}>
    <button type="button" ref=${boxRef} class=${(icon ? "icon-btn" : "btn tonal small") + (open ? " open" : "")} disabled=${disabled} title=${title}
      aria-haspopup="menu" aria-expanded=${open} aria-controls=${id} aria-label=${icon ? label : undefined}
      onClick=${() => (open ? close(false) : show())}>${icon || label}${!icon && caret && html`<${IconChevronDown} size="sm" />`}</button>
    ${open && html`<div class="dd-list" ref=${listRef} id=${id} style=${style} tabindex="-1" role="menu" aria-label=${typeof label === "string" ? label : title}>
      ${items.map((item, n) => {
        if (item === "divider") return html`<div key=${"d" + n} class="dd-divider" role="separator"></div>`;
        const mine = ++at;
        return html`<div key=${item.id} role=${item.check ? "menuitemcheckbox" : "menuitem"} aria-disabled=${!!item.disabled}
          aria-checked=${item.check ? !!item.on : undefined}
          class=${"dd-opt two" + (item.check ? " check" : "") + (mine === hi ? " dd-hi" : "") + (item.danger ? " danger" : "") + (item.disabled ? " off" : "")}
          onMouseMove=${() => !item.disabled && mine !== hi && setHi(mine)}
          onMouseDown=${(e) => { e.preventDefault(); pick(item); }}>
          <span class="dd-main">
            ${item.check && html`<span class=${"dd-tick" + (item.on ? " on" : "")} aria-hidden="true">${item.on && html`<${IconCheck} size="xs" />`}</span>`}
            ${item.mark && html`<span class="dd-mark" aria-hidden="true">${item.mark}</span>`}
            ${item.icon && html`<span class="dd-icon" aria-hidden="true">${item.icon}</span>`}
            <span class="dd-label">${item.label}</span>
            ${item.on && !item.check && html`<span class="dd-check"><${IconCheck} size="sm" /></span>`}
          </span>
          ${item.desc && html`<span class="dd-detail">${item.desc}</span>`}
        </div>`;
      })}
    </div>`}
  </div>`;
}

// A button with a main action and, joined to it, a caret that opens other ways (prompts canvas
// 2026-10-31, P1B2): the prompts step's write button says what it does ("add 8") and its menu
// changes which way it goes (add, refill culled, replace all). `label` is the main button's
// words and `onClick` its action; `menuLabel` names the caret, `items` and `onPick` are
// MenuButton's (the item `on` is the way chosen now). `filled` makes the main button the view's
// one filled button (`danger` red for a way that throws work away); otherwise both are tonal.
/**
 * @param {{
 *   label: Children,
 *   onClick: () => void,
 *   menuLabel: string,
 *   items: ReadonlyArray<MenuItem>,
 *   onPick: (id: string) => void,
 *   disabled?: boolean,
 *   menuDisabled?: boolean,
 *   filled?: boolean,
 *   danger?: boolean,
 *   title?: string,
 *   className?: string,
 * }} props
 */
export function SplitButton({ label, onClick, menuLabel, items, onPick, disabled = false, menuDisabled = false, filled = false, danger = false, title, className = "" }) {
  const look = filled ? "filled" : "tonal";
  return html`<span class=${"split split-btn " + look + (danger ? " danger" : "") + (className ? " " + className : "")}>
    <button type="button" class=${"btn " + look + (danger ? " danger" : "")} disabled=${disabled} title=${title}
      onClick=${onClick}>${label}</button>
    <${MenuButton} label=${menuLabel} icon=${html`<${IconChevronDown} size="md" />`} disabled=${menuDisabled}
      items=${items} onPick=${onPick} />
  </span>`;
}

// MenuButton's list opened at the pointer instead of under a button: a right-click's. `at` is the
// press in the window ({ x, y }); items are MenuButton's, plus `key`, the shortcut drawn at the
// right, and `on`, a tick. An item's `desc` is a second line under its label, as in MenuButton,
// so the label is never cut short for it. `head` is drawn above them (what the menu is about). The list takes the
// focus as it opens and moves away from the window's edges; Esc, a press outside it, a scroll or
// another window closes it, and `onClose` hears that as it hears a pick.
/**
 * @param {{
 *   at: { x: number, y: number },
 *   label: string,
 *   items: ReadonlyArray<MenuItem>,
 *   head?: Children,
 *   onPick: (id: string) => void,
 *   onClose: () => void,
 * }} props
 */
export function ContextMenu({ at, label, items, head = null, onPick, onClose }) {
  const listRef = useRef(null);
  const acts = items.filter((i) => i !== "divider");
  const [hi, setHi] = useState(() => Math.max(0, acts.findIndex((a) => !a.disabled)));
  const [style, setStyle] = useState(/** @type {Record<string, string | number>} */ ({ left: `${at.x}px`, top: `${at.y}px`, opacity: 0 }));
  const live = useRef(onClose);
  live.current = onClose;

  useLayoutEffect(() => {
    const list = listRef.current;
    if (!list) return;
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const w = list.offsetWidth;
    const h = Math.min(list.offsetHeight, vh - 2 * EDGE);
    const left = at.x + w + EDGE > vw ? Math.max(EDGE, at.x - w) : at.x;
    const top = at.y + h + EDGE > vh ? Math.max(EDGE, Math.min(at.y, vh - EDGE) - h) : at.y;
    setStyle({ left: `${left}px`, top: `${top}px`, maxHeight: `${vh - 2 * EDGE}px` });
    list.focus({ preventScroll: true });
  }, [at.x, at.y]);

  useEffect(() => {
    const away = (e) => { if (!(listRef.current && listRef.current.contains(e.target))) live.current(); };
    const gone = () => live.current();
    window.addEventListener("pointerdown", away, true);
    window.addEventListener("resize", gone);
    window.addEventListener("blur", gone);
    window.addEventListener("scroll", gone, true);
    return () => {
      window.removeEventListener("pointerdown", away, true);
      window.removeEventListener("resize", gone);
      window.removeEventListener("blur", gone);
      window.removeEventListener("scroll", gone, true);
    };
  }, []);

  // An item with `items` is a submenu (`ctx-sub`): it opens beside its row when the pointer rests on
  // the row, or on → or Enter; ← or Esc goes back to the menu. `subHi` is -1 until the pointer or
  // the keys are in it.
  const [sub, setSub] = useState(/** @type {{ id: string, left: number, right: number, top: number } | null} */ (null));
  const [subHi, setSubHi] = useState(-1);
  const [subStyle, setSubStyle] = useState(/** @type {Record<string, string | number>} */ ({ opacity: 0 }));
  const subRef = useRef(null);
  const parent = sub ? acts.find((a) => a.id === sub.id) : null;
  const subActs = (parent && parent.items ? parent.items : []).filter((i) => i !== "divider");

  const openSub = (item, keyed) => {
    const row = listRef.current && listRef.current.querySelector(`[data-item="${item.id}"]`);
    if (!row || item.disabled) return;
    const r = row.getBoundingClientRect();
    setSub({ id: item.id, left: r.left, right: r.right, top: r.top });
    setSubHi(keyed ? Math.max(0, (item.items || []).filter((i) => i !== "divider").findIndex((a) => !a.disabled)) : -1);
  };
  const closeSub = () => { setSub(null); setSubHi(-1); };

  // Beside its row, on the left of the menu when the window has no room on the right.
  useLayoutEffect(() => {
    const list = subRef.current;
    if (!sub || !list) return;
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const w = list.offsetWidth;
    const h = Math.min(list.offsetHeight, vh - 2 * EDGE);
    const left = sub.right + w + EDGE > vw ? Math.max(EDGE, sub.left - w) : sub.right;
    const top = Math.max(EDGE, Math.min(sub.top - 5, vh - EDGE - h));
    setSubStyle({ left: `${left}px`, top: `${top}px`, maxHeight: `${vh - 2 * EDGE}px` });
  }, [sub && sub.id, sub && sub.top]);

  const pick = (item) => {
    if (item.disabled) return;
    if (item.items) return openSub(item, true);
    onClose();
    onPick(item.id);
  };
  const stepIn = (list, at, by, set) => {
    let n = at;
    for (let k = 0; k < list.length; k++) {
      n = (n + by + list.length) % list.length;
      if (!list[n].disabled) return set(n);
    }
  };
  const step = (by) => stepIn(acts, hi, by, setHi);
  // Every key stops here, so the page under the menu does not act on it as well.
  const keys = (e) => {
    e.stopPropagation();
    const inSub = !!sub && subHi >= 0;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const by = e.key === "ArrowDown" ? 1 : -1;
      if (inSub) stepIn(subActs, subHi, by, setSubHi);
      else {
        closeSub();
        step(by);
      }
    } else if (e.key === "ArrowRight" && !inSub) {
      e.preventDefault();
      if (acts[hi] && acts[hi].items) openSub(acts[hi], true);
    } else if (e.key === "ArrowLeft" && sub) {
      e.preventDefault();
      closeSub();
    } else if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      if (inSub) { if (subActs[subHi]) pick(subActs[subHi]); }
      else if (acts[hi]) pick(acts[hi]);
    } else if (e.key === "Escape" && sub) {
      e.preventDefault();
      closeSub();
    } else if (e.key === "Escape" || e.key === "Tab") {
      e.preventDefault();
      onClose();
    }
  };
  useScrollToHighlight(listRef, true, hi);

  // One row of the menu or of a submenu; `lit` and `onLight` are its list's highlight.
  const row = (item, lit, onLight, inSub) => html`<div key=${item.id} data-item=${item.id} role="menuitem" aria-disabled=${!!item.disabled}
      aria-haspopup=${item.items ? "menu" : undefined} aria-expanded=${item.items ? !!sub && sub.id === item.id : undefined}
      class=${"dd-opt" + (item.desc ? " two" : "") + (lit ? " dd-hi" : "") + (item.danger ? " danger" : "") + (item.disabled ? " off" : "")}
      onMouseMove=${() => {
        if (item.disabled) return;
        if (!lit) onLight();
        if (inSub) return;
        if (item.items) { if (!sub || sub.id !== item.id) openSub(item, false); }
        else if (sub) closeSub();
      }}
      onMouseDown=${(e) => { e.preventDefault(); if (e.button === 0) pick(item); }}>
      <span class="dd-main">
        ${item.icon && html`<span class="dd-icon" aria-hidden="true">${item.icon}</span>`}
        <span class="dd-label">${item.label}</span>
        ${item.on && html`<span class="dd-check"><${IconCheck} size="sm" /></span>`}
        ${item.key && html`<span class="ctx-key">${item.key}</span>`}
        ${item.items && html`<span class="ctx-key ctx-more" aria-hidden="true"><${IconChevronRight} size="sm" /></span>`}
      </span>
      ${item.desc && html`<span class="dd-detail">${item.desc}</span>`}
    </div>`;

  let n = -1;
  let m = -1;
  return html`<div class="dd-list ctx-menu" ref=${listRef} style=${style} tabindex="-1" role="menu" aria-label=${label}
      onKeyDown=${keys} onContextMenu=${(e) => e.preventDefault()}>
    ${head && html`<div class="ctx-head">${head}</div>`}
    ${items.map((item, i) => {
      if (item === "divider") return html`<div key=${"d" + i} class="dd-divider" role="separator"></div>`;
      const mine = ++n;
      return row(item, mine === hi, () => setHi(mine), false);
    })}
    ${parent && parent.items && html`<div class="dd-list ctx-menu ctx-sub" ref=${subRef} style=${subStyle} role="menu"
        aria-label=${typeof parent.label === "string" ? parent.label : label}>
      ${parent.items.map((item, i) => {
        if (item === "divider") return html`<div key=${"sd" + i} class="dd-divider" role="separator"></div>`;
        const mine = ++m;
        return row(item, mine === subHi, () => setSubHi(mine), true);
      })}
    </div>`}
  </div>`;
}

// The item called `id` among `items` and their submenus, or null: what a ContextMenu's onPick names.
/** @param {ReadonlyArray<MenuItem>} items @param {string} id @returns {any} */
export function findItem(items, id) {
  for (const item of items) {
    if (item === "divider") continue;
    if (item.id === id) return item;
    const inner = item.items ? findItem(item.items, id) : null;
    if (inner) return inner;
  }
  return null;
}
