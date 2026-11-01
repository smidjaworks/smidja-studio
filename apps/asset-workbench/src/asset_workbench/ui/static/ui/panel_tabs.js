// @ts-check
"use strict";

// A side panel of docks of tabs, Photoshop's way: each part of the panel is a tab, the tabs live in
// docks stacked down the panel and each dock shows its one active tab, so two parts are on screen
// at once and nothing closes when another opens. A tab drags to another dock, or between two docks
// (a line shows where) to make a dock of its own; a dock left empty goes. Its menu (right-click, or
// the menu key / shift+F10 on a focused tab) moves it without a drag. A dock folds to its strip,
// the docks share the height (drag the bar between two), the whole panel folds to a column of
// icons, and tabs that do not fit on a strip wait behind » at its end. A tab may carry a dot when
// it holds something live (`dot`: "info" or "warn").
//
// The layout ({ docks: [{ tabs, active, folded, grow }], folded }) is the caller's to keep (a pref,
// so it is remembered per user); `onLayout` hears every change, already put right by
// `conformDocks`. What a tab holds is `render(id)`; `foot` stays under every dock, and `footFolded`
// under the icon column.
//
// ScopeRow is the one-line head of a tab that acts on frames: what it acts on, as a Segmented.

import { useLayoutEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { t } from "../lib/i18n.js";
import { ContextMenu, MenuButton } from "./menus.js";
import { Segmented } from "./toggles.js";
import { IconChevronDown, IconChevronLeft, IconChevronRight, IconChevronUp } from "./icons.js";
import { indexById } from "../lib/collections.js";

/** @typedef {{ tabs: string[], active: string, folded?: boolean, grow?: number }} Dock */
/** @typedef {{ docks: Dock[], folded?: boolean }} DockLayout */
/** @typedef {{ id: string, label: string, Icon?: any, title?: string, dot?: "info" | "warn" | null, dotTitle?: string }} PanelTab */

const DRAG_TYPE = "text/x-panel-tab";
// The least a dock that is not folded keeps when the bar between two is dragged.
const MIN_DOCK = 72;
// Room kept for the » button when some tabs do not fit.
const MORE_ROOM = 40;

// `saved` put right against the tabs there are: an unknown tab dropped, one named twice kept once,
// a missing one added to the last dock, an empty dock gone, an active tab that is not in its dock
// replaced by the dock's first. Anything unreadable starts from `fallback`.
/**
 * @param {any} saved
 * @param {ReadonlyArray<string>} ids
 * @param {DockLayout} fallback
 * @returns {DockLayout}
 */
export function conformDocks(saved, ids, fallback) {
  const source = saved && Array.isArray(saved.docks) && saved.docks.length ? saved : fallback;
  const seen = new Set();
  /** @type {Dock[]} */
  const docks = [];
  for (const dock of source.docks) {
    if (!dock || !Array.isArray(dock.tabs)) continue;
    const tabs = dock.tabs.filter((id) => ids.includes(id) && !seen.has(id) && seen.add(id));
    if (!tabs.length) continue;
    const grow = typeof dock.grow === "number" && dock.grow > 0 && Number.isFinite(dock.grow) ? dock.grow : 1;
    docks.push({ tabs, active: tabs.includes(dock.active) ? dock.active : tabs[0], folded: !!dock.folded, grow });
  }
  const missing = ids.filter((id) => !seen.has(id));
  if (missing.length) {
    if (docks.length) docks[docks.length - 1].tabs.push(...missing);
    else docks.push({ tabs: [...missing], active: missing[0], folded: false, grow: 1 });
  }
  return { docks, folded: !!source.folded };
}

// The layout with tab `id` moved: `{ dock, at }` into dock `dock` before position `at` (the end when
// left out), or `{ newDock }` into a dock of its own made at that place in the stack (0 the top).
// The tab is made the active one where it lands; a dock it leaves empty goes.
/**
 * @param {DockLayout} layout
 * @param {string} id
 * @param {{ dock: number, at?: number } | { newDock: number }} to
 * @returns {DockLayout}
 */
export function moveTab(layout, id, to) {
  /** @type {Array<{ tabs: Array<string | null>, active: string, folded?: boolean, grow?: number }>} */
  const docks = layout.docks.map((d) => ({ ...d, tabs: d.tabs.map((x) => (x === id ? null : x)) }));
  if ("newDock" in to) {
    docks.splice(Math.max(0, Math.min(docks.length, to.newDock)), 0, { tabs: [id], active: id, folded: false, grow: 1 });
  } else {
    const dock = docks[to.dock];
    if (!dock) return layout;
    const at = to.at === undefined ? dock.tabs.length : Math.max(0, Math.min(dock.tabs.length, to.at));
    dock.tabs.splice(at, 0, id);
    dock.active = id;
    dock.folded = false;
  }
  const out = docks
    .map((d) => {
      const tabs = /** @type {string[]} */ (d.tabs.filter((x) => x !== null));
      return { ...d, tabs, active: tabs.includes(d.active) ? d.active : tabs[0] };
    })
    .filter((d) => d.tabs.length > 0);
  return { ...layout, docks: out };
}

// The layout with `id` shown: active in its dock, the dock and the panel unfolded.
/**
 * @param {DockLayout} layout
 * @param {string} id
 * @returns {DockLayout}
 */
export function showTab(layout, id) {
  return {
    ...layout,
    folded: false,
    docks: layout.docks.map((d) => (d.tabs.includes(id) ? { ...d, active: id, folded: false } : d)),
  };
}

// The tabs on screen: each unfolded dock's active one, none while the panel is folded.
/** @param {DockLayout} layout */
export function shownTabs(layout) {
  return layout.folded ? [] : layout.docks.filter((d) => !d.folded).map((d) => d.active);
}

/**
 * @param {{
 *   label: string,
 *   tabs: ReadonlyArray<PanelTab>,
 *   layout: DockLayout,
 *   onLayout: (layout: DockLayout) => void,
 *   render: (id: string) => any,
 *   foot?: any,
 *   footFolded?: any,
 *   className?: string,
 * }} props
 */
export function PanelTabs({ label, tabs, layout, onLayout, render, foot = null, footFolded = null, className = "" }) {
  const byId = indexById(tabs);
  const ids = tabs.map((tab) => tab.id);
  const [drag, setDrag] = useState(/** @type {string | null} */ (null));
  const [hint, setHint] = useState(/** @type {{ dock?: number, at?: number, gap?: number } | null} */ (null));
  const [menu, setMenu] = useState(/** @type {{ id: string, at: { x: number, y: number } } | null} */ (null));
  const docksRef = useRef(/** @type {HTMLElement | null} */ (null));
  const set = (next) => onLayout(conformDocks(next, ids, layout));
  const dockOf = (id) => layout.docks.findIndex((d) => d.tabs.includes(id));
  const patchDock = (n, patch) => set({ ...layout, docks: layout.docks.map((d, i) => (i === n ? { ...d, ...patch } : d)) });

  const endDrag = () => {
    setDrag(null);
    setHint(null);
  };
  /** @param {any} to */
  const drop = (to) => {
    const id = drag;
    endDrag();
    if (id) set(moveTab(layout, id, to));
  };

  if (layout.folded) {
    return html`<div class=${"ptabs folded" + (className ? " " + className : "")} aria-label=${label}>
      <div class="ptabs-icons" role="toolbar" aria-orientation="vertical" aria-label=${label}>
        <button type="button" class="ptabs-icon" title=${t("unfold the panel")} aria-label=${t("unfold the panel")}
          onClick=${() => set({ ...layout, folded: false })}><${IconChevronLeft} size="sm" /></button>
        ${tabs.map((tab) => html`<button type="button" key=${tab.id} class="ptabs-icon" data-tab=${tab.id}
            title=${tab.dotTitle ? `${tab.label} · ${tab.dotTitle}` : tab.label} aria-label=${tab.label}
            onClick=${() => set(showTab(layout, tab.id))}>
          ${tab.Icon ? html`<${tab.Icon} size="md" />` : tab.label.slice(0, 2)}
          ${tab.dot && html`<span class=${"ptabs-dot " + tab.dot} aria-hidden="true"></span>`}
        </button>`)}
      </div>
      <span class="grow"></span>
      ${footFolded}
    </div>`;
  }

  /** @param {string} id */
  const menuItems = (id) => {
    const n = dockOf(id);
    const dock = layout.docks[n];
    const alone = dock.tabs.length === 1;
    return [
      { id: "up", label: t("move to the dock above"), disabled: n === 0 },
      { id: "down", label: t("move to the dock below"), disabled: n === layout.docks.length - 1 && alone },
      { id: "new", label: t("move to a new dock"), disabled: alone },
      "divider",
      { id: "fold", label: dock.folded ? t("unfold this dock") : t("fold this dock") },
      { id: "panel", label: t("fold the panel to icons") },
    ];
  };
  /** @param {string} id @param {string} pick */
  const menuPick = (id, pick) => {
    const n = dockOf(id);
    if (pick === "up") set(moveTab(layout, id, { dock: n - 1 }));
    else if (pick === "down") {
      // From the last dock, "below" is a dock of its own under it.
      set(n === layout.docks.length - 1 ? moveTab(layout, id, { newDock: n + 1 }) : moveTab(layout, id, { dock: n + 1 }));
    } else if (pick === "new") set(moveTab(layout, id, { newDock: n + 1 }));
    else if (pick === "fold") patchDock(n, { folded: !layout.docks[n].folded });
    else if (pick === "panel") set({ ...layout, folded: true });
  };

  // The bar between docks `n - 1` and `n`: drag it to share their height another way.
  /** @param {PointerEvent} event @param {number} n */
  const startSplit = (event, n) => {
    const host = docksRef.current;
    if (!host || drag) return;
    const els = /** @type {HTMLElement[]} */ ([...host.querySelectorAll(":scope > .ptabs-dock")]);
    const above = els[n - 1];
    const below = els[n];
    if (!above || !below) return;
    event.preventDefault();
    const h1 = above.offsetHeight;
    const h2 = below.offsetHeight;
    const g = (layout.docks[n - 1].grow || 1) + (layout.docks[n].grow || 1);
    const y0 = event.clientY;
    const move = (/** @type {PointerEvent} */ e) => {
      const top = Math.max(MIN_DOCK, Math.min(h1 + h2 - MIN_DOCK, h1 + e.clientY - y0));
      const grow = (g * top) / (h1 + h2);
      set({
        ...layout,
        docks: layout.docks.map((d, i) => (i === n - 1 ? { ...d, grow } : i === n ? { ...d, grow: g - grow } : d)),
      });
    };
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  };
  /** @param {KeyboardEvent} event @param {number} n */
  const keySplit = (event, n) => {
    const by = event.key === "ArrowUp" ? -0.1 : event.key === "ArrowDown" ? 0.1 : 0;
    if (!by) return;
    event.preventDefault();
    const a = layout.docks[n - 1].grow || 1;
    const b = layout.docks[n].grow || 1;
    const shift = Math.max(-a + 0.2, Math.min(b - 0.2, by * (a + b)));
    set({ ...layout, docks: layout.docks.map((d, i) => (i === n - 1 ? { ...d, grow: a + shift } : i === n ? { ...d, grow: b - shift } : d)) });
  };

  // A place between docks (or above the first, below the last): a drop makes a dock there; between
  // two unfolded docks it is also the bar that shares their height.
  /** @param {number} n */
  const gap = (n) => {
    const edge = n === 0 || n === layout.docks.length;
    const splits = !edge && !layout.docks[n - 1].folded && !layout.docks[n].folded;
    if (edge && !drag) return null;
    return html`<div key=${"gap" + n} class=${"ptabs-gap" + (edge ? " edge" : "") + (splits ? " split" : "") + (hint && hint.gap === n ? " drop" : "")}
      data-gap=${n} role=${splits ? "separator" : undefined} aria-orientation=${splits ? "horizontal" : undefined}
      aria-label=${splits ? t("share the height between the docks") : undefined} tabindex=${splits ? 0 : undefined}
      onPointerDown=${splits ? (/** @type {PointerEvent} */ e) => startSplit(e, n) : undefined}
      onKeyDown=${splits ? (/** @type {KeyboardEvent} */ e) => keySplit(e, n) : undefined}
      onDragOver=${(/** @type {DragEvent} */ e) => {
        if (!drag) return;
        e.preventDefault();
        if (!hint || hint.gap !== n) setHint({ gap: n });
      }}
      onDrop=${(/** @type {DragEvent} */ e) => {
        e.preventDefault();
        drop({ newDock: n });
      }}></div>`;
  };

  return html`<div class=${"ptabs" + (drag ? " dragging" : "") + (className ? " " + className : "")} aria-label=${label}>
    <div class="ptabs-docks" ref=${docksRef}>
      ${layout.docks.flatMap((dock, n) => [
        gap(n),
        html`<${DockView} key=${dock.tabs.join(",")} dock=${dock} n=${n} first=${n === 0} byId=${byId} render=${render}
          drag=${drag} hint=${hint && hint.dock === n ? hint.at : null}
          onPick=${(/** @type {string} */ id) => patchDock(n, { active: id, folded: false })}
          onFold=${() => patchDock(n, { folded: !dock.folded })}
          onFoldPanel=${() => set({ ...layout, folded: true })}
          onMenu=${(/** @type {string} */ id, /** @type {{x: number, y: number}} */ at) => setMenu({ id, at })}
          onDragStart=${(/** @type {string} */ id) => setDrag(id)}
          onDragEnd=${endDrag}
          onHint=${(/** @type {number} */ at) => (!hint || hint.dock !== n || hint.at !== at) && setHint({ dock: n, at })}
          onDrop=${(/** @type {number} */ at) => drop({ dock: n, at })} />`,
      ])}
      ${gap(layout.docks.length)}
    </div>
    ${foot}
    ${menu && byId.has(menu.id) && html`<${ContextMenu} at=${menu.at} label=${t("{name} tab", { name: byId.get(menu.id)?.label || menu.id })}
      items=${menuItems(menu.id)} onPick=${(/** @type {string} */ pick) => menuPick(menu.id, pick)} onClose=${() => setMenu(null)} />`}
  </div>`;
}

// One dock: its strip (the tabs that fit, » for the rest, fold buttons) and its active tab's body.
/**
 * @param {{
 *   dock: Dock, n: number, first: boolean, byId: Map<string, PanelTab>, render: (id: string) => any,
 *   drag: string | null, hint: number | null | undefined,
 *   onPick: (id: string) => void, onFold: () => void, onFoldPanel: () => void,
 *   onMenu: (id: string, at: { x: number, y: number }) => void,
 *   onDragStart: (id: string) => void, onDragEnd: () => void,
 *   onHint: (at: number) => void, onDrop: (at: number) => void,
 * }} props
 */
function DockView({ dock, n, first, byId, render, drag, hint, onPick, onFold, onFoldPanel, onMenu, onDragStart, onDragEnd, onHint, onDrop }) {
  const stripRef = useRef(/** @type {HTMLElement | null} */ (null));
  const toolsRef = useRef(/** @type {HTMLElement | null} */ (null));
  const widths = useRef(/** @type {Record<string, number>} */ ({}));
  const [fit, setFit] = useState(dock.tabs.length);

  // How many tabs fit on the strip, from the widths each had when it was last drawn there.
  useLayoutEffect(() => {
    const strip = stripRef.current;
    if (!strip) return undefined;
    const measure = () => {
      strip.querySelectorAll("[data-tab]").forEach((el) => {
        const id = /** @type {HTMLElement} */ (el).dataset.tab;
        if (id) widths.current[id] = /** @type {HTMLElement} */ (el).offsetWidth;
      });
      if (dock.tabs.some((id) => !(id in widths.current))) return setFit(dock.tabs.length);
      const room = strip.clientWidth - (toolsRef.current ? toolsRef.current.offsetWidth : 0);
      let used = 0;
      let k = 0;
      for (const id of dock.tabs) {
        if (used + widths.current[id] > room) break;
        used += widths.current[id];
        k++;
      }
      while (k < dock.tabs.length && k > 1 && used + MORE_ROOM > room) used -= widths.current[dock.tabs[--k]];
      setFit(Math.max(1, k));
    };
    measure();
    if (typeof ResizeObserver === "undefined") return undefined;
    const watch = new ResizeObserver(measure);
    watch.observe(strip);
    return () => watch.disconnect();
  }, [dock.tabs.join(",")]);

  // The active tab is always on the strip, in the last place that fits when it would not be.
  let shown = dock.tabs.slice(0, fit);
  if (!shown.includes(dock.active)) shown = [...shown.slice(0, Math.max(0, fit - 1)), dock.active];
  const rest = dock.tabs.filter((id) => !shown.includes(id));

  // Where a dragged tab would land among the tabs shown, by the pointer's x.
  /** @param {DragEvent} e */
  const atOf = (e) => {
    const els = /** @type {HTMLElement[]} */ ([...(stripRef.current ? stripRef.current.querySelectorAll("[data-tab]") : [])]);
    for (const el of els) {
      const box = el.getBoundingClientRect();
      if (e.clientX < box.left + box.width / 2) return dock.tabs.indexOf(el.dataset.tab || "");
    }
    return dock.tabs.length;
  };
  /** @param {KeyboardEvent} e @param {string} id */
  const keys = (e, id) => {
    if (e.key === "ContextMenu" || (e.key === "F10" && e.shiftKey)) {
      e.preventDefault();
      const box = /** @type {HTMLElement} */ (e.currentTarget).getBoundingClientRect();
      onMenu(id, { x: box.left, y: box.bottom });
      return;
    }
    const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    e.preventDefault();
    const next = shown[(shown.indexOf(id) + step + shown.length) % shown.length];
    onPick(next);
    /** @type {HTMLElement | null | undefined} */ (stripRef.current?.querySelector(`[data-tab="${next}"]`))?.focus();
  };

  const tab = (id) => {
    const info = byId.get(id);
    if (!info) return null;
    const on = id === dock.active;
    return html`<button type="button" role="tab" key=${id} data-tab=${id} draggable="true"
      class=${"ptabs-tab" + (on ? " on" : "") + (drag === id ? " moving" : "") + (hint === dock.tabs.indexOf(id) ? " drop-before" : "")}
      aria-selected=${on} tabindex=${on ? 0 : -1}
      title=${[info.title, info.dotTitle].filter(Boolean).join(" · ") || undefined}
      onClick=${() => onPick(id)} onKeyDown=${(/** @type {KeyboardEvent} */ e) => keys(e, id)}
      onContextMenu=${(/** @type {MouseEvent} */ e) => { e.preventDefault(); onMenu(id, { x: e.clientX, y: e.clientY }); }}
      onDragStart=${(/** @type {DragEvent} */ e) => {
        if (e.dataTransfer) {
          e.dataTransfer.setData(DRAG_TYPE, id);
          e.dataTransfer.effectAllowed = "move";
        }
        onDragStart(id);
      }}
      onDragEnd=${onDragEnd}>
      ${info.label}${info.dot && html`<span class=${"ptabs-dot " + info.dot} aria-hidden="true"></span>`}
    </button>`;
  };

  return html`<section class=${"ptabs-dock" + (dock.folded ? " folded" : "")} data-dock=${n}
      style=${dock.folded ? "" : `flex: ${dock.grow || 1} 1 0`}>
    <div class=${"ptabs-strip" + (hint === dock.tabs.length ? " drop-end" : "")} ref=${stripRef}
      role="tablist" aria-label=${t("dock {n}", { n: n + 1 })}
      onDragOver=${(/** @type {DragEvent} */ e) => {
        if (!drag) return;
        e.preventDefault();
        onHint(atOf(e));
      }}
      onDrop=${(/** @type {DragEvent} */ e) => {
        e.preventDefault();
        onDrop(atOf(e));
      }}>
      ${shown.map(tab)}
      ${rest.length > 0 && html`<${MenuButton} className="ptabs-more" label=${`» ${rest.length}`}
        title=${t("the tabs that do not fit")}
        items=${rest.map((id) => ({ id, label: byId.get(id)?.label || id, desc: byId.get(id)?.dotTitle }))} onPick=${onPick} />`}
      <span class="ptabs-tools" ref=${toolsRef}>
        <button type="button" class="ptabs-fold" title=${dock.folded ? t("unfold this dock") : t("fold this dock")}
          aria-label=${dock.folded ? t("unfold this dock") : t("fold this dock")} aria-expanded=${!dock.folded} onClick=${onFold}>
          ${dock.folded ? html`<${IconChevronDown} size="sm" />` : html`<${IconChevronUp} size="sm" />`}
        </button>
        ${first && html`<button type="button" class="ptabs-fold" title=${t("fold the panel to icons")}
          aria-label=${t("fold the panel to icons")} onClick=${onFoldPanel}><${IconChevronRight} size="sm" /></button>`}
      </span>
    </div>
    ${!dock.folded && html`<div class="ptabs-body" role="tabpanel" aria-label=${byId.get(dock.active)?.label} data-body=${dock.active}>
      ${render(dock.active)}
    </div>`}
  </section>`;
}

// The head of a tab that acts on frames: a word ("on", "copy to") and what it acts on.
/**
 * @param {{
 *   label: string,
 *   lead?: string,
 *   value: string,
 *   options: ReadonlyArray<any>,
 *   onChange: (value: any) => void,
 * }} props
 */
export function ScopeRow({ label, lead = "", value, options, onChange }) {
  return html`<div class="ptabs-scope">
    ${lead && html`<span class="ptabs-scope-lead">${lead}</span>`}
    <${Segmented} className="ptabs-scope-seg" label=${label} value=${value} options=${options} onChange=${onChange} />
  </div>`;
}
