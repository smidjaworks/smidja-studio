// The layout of a panel of docks of tabs (ui/panel_tabs.tsx), as plain data: what each dock holds,
// which tab it shows, whether it is folded and how much of the height it takes, and the tab that
// has the whole column while the other docks wait (`solo`; the docks are not changed by it). Pure functions
// only, so a layout read back from a pref is mended here and a move is tested without a page.

import type { ComponentType } from "preact";
import type { IconProps } from "./icons.js";
import { clamp } from "../lib/format.js";
import { t } from "../lib/i18n.js";

export type Dock = { tabs: string[]; active: string; folded?: boolean; grow?: number };
// `front` is the tab shown or picked last: its dock is the one open where one is open at a time.
export type DockLayout = { docks: Dock[]; folded?: boolean; solo?: string; front?: string };
export type PanelTab = {
  id: string;
  label: string;
  Icon?: ComponentType<IconProps>;
  title?: string;
  dot?: "info" | "warn" | null;
  dotTitle?: string;
  // A tab that needs the height: shown, it takes the whole column until the person goes back.
  solo?: boolean;
};
// Where a tab moves: into dock `dock` before position `at` (the end when left out), or into a
// dock of its own made at place `newDock` in the stack (0 the top).
export type DockTarget = { dock: number; at?: number } | { newDock: number };

// The least a dock that is not folded keeps when the bar between two is dragged.
export const MIN_DOCK = 72;

const isGrow = (grow: unknown): grow is number =>
  typeof grow === "number" && grow > 0 && Number.isFinite(grow);

// The dock that has the column to itself, -1 while the docks share it: the one showing the solo
// tab. One dock alone, a folded dock or another tab picked in it, and nothing is solo.
export function soloDock(layout: DockLayout): number {
  if (!layout.solo || layout.docks.length < 2) return -1;
  return layout.docks.findIndex((dock) => !dock.folded && dock.active === layout.solo);
}

// `saved` put right against the tabs there are: an unknown tab dropped, one named twice kept once,
// a missing one added to the last dock, an empty dock gone, an active tab that is not in its dock
// replaced by the dock's first, a solo tab that is no longer shown forgotten. Anything unreadable
// starts from `fallback`.
export function conformDocks(saved: unknown, ids: ReadonlyArray<string>, fallback: DockLayout): DockLayout {
  const read = saved as Partial<DockLayout> | null | undefined;
  const source: DockLayout = read && Array.isArray(read.docks) && read.docks.length ? read as DockLayout : fallback;
  const seen = new Set<string>();
  const docks: Dock[] = [];
  for (const dock of source.docks) {
    if (!dock || !Array.isArray(dock.tabs)) continue;
    const tabs = dock.tabs.filter((id) => ids.includes(id) && !seen.has(id) && seen.add(id));
    if (!tabs.length) continue;
    const grow = isGrow(dock.grow) ? dock.grow : 1;
    docks.push({ tabs, active: tabs.includes(dock.active) ? dock.active : tabs[0], folded: !!dock.folded, grow });
  }
  const missing = ids.filter((id) => !seen.has(id));
  if (missing.length) {
    if (docks.length) docks[docks.length - 1].tabs.push(...missing);
    else docks.push({ tabs: [...missing], active: missing[0], folded: false, grow: 1 });
  }
  const front = typeof source.front === "string" && seen.has(source.front) ? source.front : undefined;
  const laid: DockLayout = { docks, folded: !!source.folded, front };
  const solo = typeof source.solo === "string" ? source.solo : undefined;
  return soloDock({ ...laid, solo }) >= 0 ? { ...laid, solo } : laid;
}

type DockInMove = Omit<Dock, "tabs"> & { tabs: Array<string | null> };

// The layout with tab `id` moved to `to`. The tab is made the active one where it lands; a dock it
// leaves empty goes.
export function moveTab(layout: DockLayout, id: string, to: DockTarget): DockLayout {
  const docks: DockInMove[] = layout.docks.map((dock) => ({
    ...dock,
    tabs: dock.tabs.map((tab) => (tab === id ? null : tab)),
  }));
  if ("newDock" in to) {
    docks.splice(clamp(to.newDock, 0, docks.length), 0, { tabs: [id], active: id, folded: false, grow: 1 });
  } else {
    const dock = docks[to.dock];
    if (!dock) return layout;
    const at = to.at === undefined ? dock.tabs.length : clamp(to.at, 0, dock.tabs.length);
    dock.tabs.splice(at, 0, id);
    dock.active = id;
    dock.folded = false;
  }
  const kept = docks
    .map((dock) => {
      const tabs = dock.tabs.filter((tab): tab is string => tab !== null);
      return { ...dock, tabs, active: tabs.includes(dock.active) ? dock.active : tabs[0] };
    })
    .filter((dock) => dock.tabs.length > 0);
  return { ...layout, docks: kept, front: id };
}

// The layout with `id` shown: active in its dock, the dock and the panel unfolded. With
// `takesColumn` (a solo tab) it has the column; any other tab shown ends that, so it is seen.
export function showTab(layout: DockLayout, id: string, takesColumn = false): DockLayout {
  return {
    ...layout,
    folded: false,
    front: id,
    solo: takesColumn ? id : undefined,
    docks: layout.docks.map((dock) => (dock.tabs.includes(id) ? { ...dock, active: id, folded: false } : dock)),
  };
}

// The tabs on screen: each unfolded dock's active one (the solo tab alone while it has the
// column), none while the panel is folded.
export function shownTabs(layout: DockLayout): string[] {
  if (layout.folded) return [];
  if (soloDock(layout) >= 0) return [layout.solo as string]; // soloDock found it
  return layout.docks.filter((dock) => !dock.folded).map((dock) => dock.active);
}

// The layout with tab `id` picked on dock `at`'s strip; a solo tab takes the column (picked again
// after going back, it takes it again).
export function pickedTab(layout: DockLayout, at: number, id: string, takesColumn = false): DockLayout {
  return { ...patchedDock(layout, at, { active: id, folded: false }), front: id, solo: takesColumn ? id : layout.solo };
}

// The layout with the docks sharing the column again, each as it was.
export const backToDocks = (layout: DockLayout): DockLayout => ({ ...layout, solo: undefined });

// The layout with dock `at` changed by `patch`.
export function patchedDock(layout: DockLayout, at: number, patch: Partial<Dock>): DockLayout {
  return { ...layout, docks: layout.docks.map((dock, i) => (i === at ? { ...dock, ...patch } : dock)) };
}

// The layout as it is drawn where one dock is open at a time (`oneOpen`, a low window): the docks
// besides the front tab's folded to their strips, the layout itself untouched, so a taller window
// shows them again. Unchanged with one dock open, a solo tab or the panel folded.
export function laidOut(layout: DockLayout, oneOpen: boolean): DockLayout {
  if (!oneOpen || layout.folded || soloDock(layout) >= 0) return layout;
  const isOpen = (dock: Dock): boolean => !dock.folded;
  if (layout.docks.filter(isOpen).length < 2) return layout;
  const front = layout.docks.findIndex((dock) => isOpen(dock) && dock.tabs.includes(layout.front ?? ""));
  const open = front >= 0 ? front : layout.docks.findIndex(isOpen);
  return { ...layout, docks: layout.docks.map((dock, i) => (i === open ? dock : { ...dock, folded: true })) };
}

// The layout with dock `at` folded or, unfolded, brought to the front; `oneOpen` as it is drawn.
export function foldedDock(layout: DockLayout, at: number, oneOpen = false): DockLayout {
  const isFolded = !!laidOut(layout, oneOpen).docks[at].folded;
  return { ...patchedDock(layout, at, { folded: !isFolded }), front: isFolded ? layout.docks[at].active : layout.front };
}

// The layout with docks `below - 1` and `below` taking `aboveGrow` and `belowGrow` of the height.
export function sharedHeight(layout: DockLayout, below: number, aboveGrow: number, belowGrow: number): DockLayout {
  return {
    ...layout,
    docks: layout.docks.map((dock, i) =>
      i === below - 1 ? { ...dock, grow: aboveGrow } : i === below ? { ...dock, grow: belowGrow } : dock,
    ),
  };
}

// The bar above dock `below` moved a tenth of the two docks' height by the arrow keys (`step` -1
// up, 1 down), each dock keeping at least a fifth of a share.
export function nudgedHeight(layout: DockLayout, below: number, step: number): DockLayout {
  const aboveGrow = layout.docks[below - 1].grow || 1;
  const belowGrow = layout.docks[below].grow || 1;
  const shift = clamp(step * 0.1 * (aboveGrow + belowGrow), -aboveGrow + 0.2, belowGrow - 0.2);
  return sharedHeight(layout, below, aboveGrow + shift, belowGrow - shift);
}

// What a tab's menu offers: moving it a dock up or down or to a dock of its own, folding; for a
// solo tab (`canSolo`) among several docks, the column taken or given back.
export function dockMenuItems(layout: DockLayout, id: string, canSolo = false): MenuItem[] {
  const at = layout.docks.findIndex((dock) => dock.tabs.includes(id));
  const dock = layout.docks[at];
  const isAlone = dock.tabs.length === 1;
  const hasColumn = layout.solo === id && soloDock(layout) === at;
  const column: MenuItem[] = canSolo && layout.docks.length > 1
    ? [{ id: "solo", label: hasColumn ? t("back among the docks") : t("take the whole column") }, "divider"]
    : [];
  return [
    ...column,
    { id: "up", label: t("move to the dock above"), disabled: at === 0 },
    { id: "down", label: t("move to the dock below"), disabled: at === layout.docks.length - 1 && isAlone },
    { id: "new", label: t("move to a new dock"), disabled: isAlone },
    "divider",
    { id: "fold", label: dock.folded ? t("unfold this dock") : t("fold this dock") },
    { id: "panel", label: t("fold the panel to icons") },
  ];
}

// The layout after `pick` from tab `id`'s menu (dockMenuItems' ids); unchanged for an unknown one.
export function pickedFromDockMenu(layout: DockLayout, id: string, pick: string, oneOpen = false): DockLayout {
  const at = layout.docks.findIndex((dock) => dock.tabs.includes(id));
  const isLast = at === layout.docks.length - 1;
  if (pick === "up") return moveTab(layout, id, { dock: at - 1 });
  // From the last dock, "below" is a dock of its own under it.
  if (pick === "down") return moveTab(layout, id, isLast ? { newDock: at + 1 } : { dock: at + 1 });
  if (pick === "new") return moveTab(layout, id, { newDock: at + 1 });
  if (pick === "fold") return foldedDock(layout, at, oneOpen);
  if (pick === "panel") return { ...layout, folded: true };
  if (pick === "solo") return layout.solo === id && soloDock(layout) === at ? backToDocks(layout) : showTab(layout, id, true);
  return layout;
}
