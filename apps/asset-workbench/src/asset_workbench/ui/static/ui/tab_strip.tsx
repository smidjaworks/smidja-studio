// A place's own tabs (generate's run tabs, the board's boards), on one strip under the project
// tabs: each tab its name, a word after it and a count, the active one underlined in its colour
// (`--kind`), × to close it when there is more than one, then "+ new … ▾" and what the place
// puts at the strip's end. What a tab is and what its menu does stay with the place. The strip is
// a toolbar (its tabs close, rename and open menus, which a tablist's tabs cannot hold), each tab
// a button pressed while it is the one shown.

import type { ComponentChildren, JSX } from "preact";
import { MenuButton } from "./menus.js";
import { IconChevronDown, IconPlus, IconX } from "./icons.js";
import { t } from "../lib/i18n.js";
import { IconButton } from "./icon_button.js";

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

type Point = { x: number; y: number };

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
    <span class={"run-tab" + (isActive ? " on" : "") + (tab.kind ? " " + tab.kind : "")} title={tab.title}>
      <button type="button" class="rt-open" aria-pressed={isActive} onClick={() => !isActive && onOpen(tab.id)}
        onDblClick={onRename ? () => onRename(tab.id) : undefined} onContextMenu={onMenu ? handleMenu : undefined}>
        {tab.lead}
        <b class="rt-name">{tab.name}</b>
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
// one tab too: a place that can have nothing open, the frame places); onMenu(id, at) is the tab's
// right-click, onRename(id) its double-click.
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
  onRename?: ((id: string) => void) | null;
  newLabel: ComponentChildren;
  newTitle?: string;
  newItems: ReadonlyArray<MenuItem>;
  onNew: (id: string) => void;
  end?: ComponentChildren;
};

export function TabStrip({ label, className = "", tabs, active, onOpen, onClose = null, closeTitle = t("close this tab"), closeLast = false,
  onMenu = null, onRename = null, newLabel, newTitle, newItems, onNew, end = null }: TabStripProps): JSX.Element {
  return (
    <div class={"run-tabs" + (className ? " " + className : "")} role="toolbar" aria-label={label}>
      {tabs.map((tab) => (
        <StripTabView key={tab.id} tab={tab} isActive={tab.id === active} canClose={closeLast || tabs.length > 1} closeTitle={closeTitle}
          onOpen={onOpen} onClose={onClose} onMenu={onMenu} onRename={onRename} />
      ))}
      <MenuButton className="run-tab-new" title={newTitle}
        label={<><IconPlus size="sm" /> {newLabel} <IconChevronDown size="sm" /></>}
        items={newItems} onPick={onNew} />
      <span class="grow"></span>
      {end}
    </div>
  );
}
