// A place's own tabs (generate's run tabs, the board's boards), on one strip under the project
// tabs: each tab its name, a word after it and a count, the active one underlined in its colour
// (`--kind`), × to close it when there is more than one, then "+ new … ▾" and what the place
// puts at the strip's end. What a tab is and what its menu does stay with the place. The strip is
// a toolbar (its tabs close, rename and open menus, which a tablist's tabs cannot hold), each tab
// a button pressed while it is the one shown. Only the tabs scroll: the one shown is kept in view,
// and "+ new … ▾" and the end stay where they are.

import type { ComponentChildren, JSX, RefObject } from "preact";
import { useLayoutEffect, useRef, useState } from "../vendor/hooks.module.js";
import { MenuButton } from "./menus.js";
import { IconChevronDown, IconPlus, IconX } from "./icons.js";
import { classes } from "../lib/format.js";
import { t } from "../lib/i18n.js";
import type { Point } from "../lib/pointer.js";
import { IconButton } from "./icon_button.js";
import { TabMenu } from "./tab_menu.js";

// kind   a class suffix (`k-image`) that sets the underline's colour
// lead   what goes before the name (generate's pipeline icon or render ring)
// tail   what goes in the count's place (generate's done / total)
// fixed  a tab that never closes (the recipes place's all runs)
export type StripTab = {
  id: string;
  name: ComponentChildren;
  sub?: ComponentChildren;
  count?: ComponentChildren;
  countTitle?: string;
  kind?: string;
  lead?: ComponentChildren;
  tail?: ComponentChildren;
  title?: string;
  closeLabel?: string;
  fixed?: boolean;
};

type StripTabViewProps = {
  tab: StripTab;
  isActive: boolean;
  canClose: boolean;
  closeTitle: string;
  onOpen: (id: string) => void;
  onClose: ((id: string) => void) | null;
  onMenu: ((id: string, at: Point) => void) | null;
  onRename: ((id: string) => void) | null;
};

function StripTabView({ tab, isActive, canClose, closeTitle, onOpen, onClose, onMenu, onRename }: StripTabViewProps): JSX.Element {
  const handleMenu = (event: MouseEvent) => {
    event.preventDefault();
    if (onMenu) onMenu(tab.id, { x: event.clientX, y: event.clientY });
  };
  return (
    <span class={classes("run-tab", isActive && "on", tab.kind)} title={tab.title}
      onContextMenu={onMenu ? handleMenu : undefined}>
      <button type="button" class="rt-open" aria-pressed={isActive} onClick={() => !isActive && onOpen(tab.id)}
        onDblClick={onRename ? () => onRename(tab.id) : undefined}>
        {tab.lead}
        <b class="rt-name" title={typeof tab.name === "string" ? tab.name : undefined}>{tab.name}</b>
        {tab.sub && <span class="rt-task">· {tab.sub}</span>}
        {tab.tail || (tab.count != null && <span class="rt-count" title={tab.countTitle}>{tab.count}</span>)}
      </button>
      {onClose && canClose && !tab.fixed && (
        <IconButton icon={IconX} size="sm" look="close" label={tab.closeLabel || t("close {name}", { name: tab.name })} hint={closeTitle}
          onClick={() => onClose(tab.id)} />
      )}
    </span>
  );
}

// onClose(id) when given, and when there are two tabs or more, puts × on each (`closeLast` on the
// one tab too: a place that can have nothing open, the frame places); onRename(id) is its
// double-click. With onCloseMany(ids) a tab's right-click has the ways to close (tab_menu.tsx),
// under the place's own `menuItems`, heard by onMenuPick(id, item); onMenu(id, at) is a right-click
// menu all the place's own instead (the board, whose × removes a board).
type TabStripProps = {
  label: string;
  className?: string;
  tabs: ReadonlyArray<StripTab>;
  active: string | null;
  onOpen: (id: string) => void;
  onClose?: ((id: string) => void) | null;
  closeTitle?: string;
  closeLast?: boolean;
  onMenu?: ((id: string, at: Point) => void) | null;
  onCloseMany?: ((ids: string[]) => void) | null;
  menuItems?: ReadonlyArray<MenuItem>;
  onMenuPick?: (id: string, item: string) => void;
  onRename?: ((id: string) => void) | null;
  newLabel: ComponentChildren;
  newTitle?: string;
  newItems: ReadonlyArray<MenuItem>;
  onNew: (id: string) => void;
  end?: ComponentChildren;
};

// Keeps the tab shown inside the strip's scrolled part, as it opens and as tabs come and go.
function useShownTab(active: string | null, count: number): RefObject<HTMLDivElement | null> {
  const scroller = useRef<HTMLDivElement | null>(null);
  useLayoutEffect(() => {
    const box = scroller.current;
    const tab = box && box.querySelector<HTMLElement>(".run-tab.on");
    if (!box || !tab) return;
    const [edge, shown] = [box.getBoundingClientRect(), tab.getBoundingClientRect()];
    if (shown.left < edge.left) box.scrollLeft += shown.left - edge.left;
    else if (shown.right > edge.right) box.scrollLeft += shown.right - edge.right;
  }, [active, count]);
  return scroller;
}

export function TabStrip({ label, className = "", tabs, active, onOpen, onClose = null, closeTitle = t("close this tab"), closeLast = false,
  onMenu = null, onCloseMany = null, menuItems = [], onMenuPick, onRename = null, newLabel, newTitle, newItems, onNew, end = null }: TabStripProps): JSX.Element {
  const [menu, setMenu] = useState<{ id: string; at: Point } | null>(null);
  const scroller = useShownTab(active, tabs.length);
  const canClose = closeLast || tabs.length > 1;
  const handleMenu = onMenu || (onCloseMany ? (id: string, at: Point) => setMenu({ id, at }) : null);
  const asked = menu && tabs.find((tab) => tab.id === menu.id);
  return (
    <div class={classes("run-tabs", className)} role="toolbar" aria-label={label}>
      <div class="run-tabs-scroll" ref={scroller}>
        {tabs.map((tab) => (
          <StripTabView key={tab.id} tab={tab} isActive={tab.id === active} canClose={canClose} closeTitle={closeTitle}
            onOpen={onOpen} onClose={onClose} onMenu={handleMenu} onRename={onRename} />
        ))}
      </div>
      <MenuButton className="run-tab-new" title={newTitle}
        label={<><IconPlus size="sm" /> {newLabel} <IconChevronDown size="sm" /></>}
        items={newItems} onPick={onNew} />
      <span class="grow"></span>
      {end}
      {menu && asked && onCloseMany && <TabMenu tabs={tabs} id={menu.id} name={typeof asked.name === "string" ? asked.name : ""} at={menu.at}
        canClose={canClose} own={asked.fixed ? [] : menuItems} onOwn={(item) => onMenuPick?.(menu.id, item)} onClose={onCloseMany} onDone={() => setMenu(null)} />}
    </div>
  );
}
