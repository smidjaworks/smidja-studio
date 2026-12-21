// A side panel of docks of tabs, Photoshop's way: each part of the panel is a tab, the tabs live in
// docks stacked down the panel and each dock shows its one active tab, so two parts are on screen
// at once and nothing closes when another opens. A tab drags to another dock, or between two docks
// (a line shows where) to make a dock of its own; a dock left empty goes. Its menu (right-click, or
// the menu key / shift+F10 on a focused tab) moves it without a drag. A dock folds to its strip,
// the docks share the height (drag the bar between two), the whole panel folds to a column of
// icons, and tabs that do not fit on a strip wait behind » at its end. A tab may carry a dot when
// it holds something live (`dot`: "info" or "warn"). A tab that needs the height (`solo`) takes the
// whole column when it is picked: the other docks wait, untouched, behind "back to two docks" on
// its strip (or its menu), and come back exactly as they were.
//
// The layout ({ docks: [{ tabs, active, folded, grow }], folded }) is the caller's to keep (a pref,
// so it is remembered per user); `onLayout` hears every change, already put right by
// `conformDocks`. What a tab holds is `render(id)`; `foot` stays under every dock, and `footFolded`
// under the icon column. The layout's pure functions are ui/panel_tabs_layout.ts, one dock is
// ui/panel_tabs_dock.tsx; this module is the one the page imports.
//
// `head` sits over every dock, for all the tabs: what their acts land on (a ScopeRow). `oneOpen`
// leaves one dock open and draws the others as their strips, the caller's layout untouched: a window
// too low for two (lib/low_window.ts). ScopeRow is that one line, or a tab's own head: what it acts on, as a Segmented.
// TabCap is the small caption over a group of a tab's knobs.

import type { JSX, RefObject } from "preact";
import { useRef, useState } from "../vendor/hooks.module.js";
import { t } from "../lib/i18n.js";
import { ContextMenu } from "./menus.js";
import { Segmented } from "./toggles.js";
import { IconChevronLeft } from "./icons.js";
import { indexById } from "../lib/collections.js";
import { dragOnWindow } from "../lib/pointer.js";
import { DockView } from "./panel_tabs_dock.js";
import {
  MIN_DOCK, backToDocks, conformDocks, dockMenuItems, foldedDock, laidOut, moveTab, nudgedHeight, patchedDock, pickedFromDockMenu, pickedTab,
  sharedHeight, showTab, soloDock,
} from "./panel_tabs_layout.js";
import type { DockLayout, DockTarget, PanelTab } from "./panel_tabs_layout.js";
import { IconButton } from "./icon_button.js";

export { conformDocks, laidOut, moveTab, showTab, shownTabs } from "./panel_tabs_layout.js";
export type { Dock, DockLayout, PanelTab } from "./panel_tabs_layout.js";

// Where a dragged tab would land: in dock `dock` before tab `at`, or in the gap `gap`.
type DropHint = { dock?: number; at?: number; gap?: number };
type TabMenu = { id: string; at: { x: number; y: number } };

type FoldedPanelProps = {
  label: string;
  tabs: ReadonlyArray<PanelTab>;
  className: string;
  footFolded: Children;
  onUnfold: () => void;
  onShow: (id: string) => void;
};

// The panel folded to a column of icons, one per tab; a click shows that tab.
function FoldedPanel({ label, tabs, className, footFolded, onUnfold, onShow }: FoldedPanelProps): JSX.Element {
  return (
    <div class={"ptabs folded" + (className ? " " + className : "")} aria-label={label}>
      <div class="ptabs-icons" role="toolbar" aria-orientation="vertical" aria-label={label}>
        <IconButton icon={IconChevronLeft} size="sm" look="ptabs-icon" label={t("unfold the panel")} onClick={onUnfold} />
        {tabs.map((tab) => (
          <button type="button" key={tab.id} class="ptabs-icon" data-tab={tab.id}
            title={tab.dotTitle ? `${tab.label} · ${tab.dotTitle}` : tab.label} aria-label={tab.label}
            onClick={() => onShow(tab.id)}>
            {tab.Icon ? <tab.Icon size="md" /> : tab.label.slice(0, 2)}
            {tab.dot && <span class={"ptabs-dot " + tab.dot} aria-hidden="true"></span>}
          </button>
        ))}
      </div>
      <span class="grow"></span>
      {footFolded}
    </div>
  );
}

// Dragging the bar above dock `below` shares the two docks' height another way.
function startHeightDrag(
  event: PointerEvent, below: number, layout: DockLayout, host: HTMLElement, onLayout: (layout: DockLayout) => void,
): void {
  const docks = [...host.querySelectorAll<HTMLElement>(":scope > .ptabs-dock")];
  const [above, under] = [docks[below - 1], docks[below]];
  if (!above || !under) return;
  event.preventDefault();
  const total = above.offsetHeight + under.offsetHeight;
  const grows = (layout.docks[below - 1].grow || 1) + (layout.docks[below].grow || 1);
  const startTop = above.offsetHeight;
  const startY = event.clientY;
  dragOnWindow((moved) => {
    const top = Math.max(MIN_DOCK, Math.min(total - MIN_DOCK, startTop + moved.clientY - startY));
    const aboveGrow = (grows * top) / total;
    onLayout(sharedHeight(layout, below, aboveGrow, grows - aboveGrow));
  });
}

type DockGapProps = {
  place: number;
  layout: DockLayout;
  isDragging: boolean;
  isDropTarget: boolean;
  docksRef: RefObject<HTMLDivElement | null>;
  onLayout: (layout: DockLayout) => void;
  onHint: () => void;
  onDrop: () => void;
};

// A place between docks (or above the first, below the last): a drop makes a dock there; between
// two unfolded docks it is also the bar that shares their height.
function DockGap({ place, layout, isDragging, isDropTarget, docksRef, onLayout, onHint, onDrop }: DockGapProps): JSX.Element | null {
  const isEdge = place === 0 || place === layout.docks.length;
  const splits = !isEdge && !layout.docks[place - 1].folded && !layout.docks[place].folded;
  if (isEdge && !isDragging) return null;
  const handlePointerDown = (event: PointerEvent) => {
    if (docksRef.current && !isDragging) startHeightDrag(event, place, layout, docksRef.current, onLayout);
  };
  const handleKeyDown = (event: KeyboardEvent) => {
    const step = event.key === "ArrowUp" ? -1 : event.key === "ArrowDown" ? 1 : 0;
    if (!step) return;
    event.preventDefault();
    onLayout(nudgedHeight(layout, place, step));
  };
  return (
    <div class={"ptabs-gap" + (isEdge ? " edge" : "") + (splits ? " split" : "") + (isDropTarget ? " drop" : "")}
      data-gap={place} role={splits ? "separator" : undefined} aria-orientation={splits ? "horizontal" : undefined}
      aria-label={splits ? t("share the height between the docks") : undefined} tabindex={splits ? 0 : undefined}
      onPointerDown={splits ? handlePointerDown : undefined} onKeyDown={splits ? handleKeyDown : undefined}
      onDragOver={(event) => {
        if (!isDragging) return;
        event.preventDefault();
        onHint();
      }}
      onDrop={(event) => {
        event.preventDefault();
        onDrop();
      }}></div>
  );
}

// The tab being dragged and where it would land; `drop` moves it there.
function useTabDrag(layout: DockLayout, setLayout: (layout: DockLayout) => void) {
  const [dragging, setDragging] = useState<string | null>(null);
  const [hint, setHint] = useState<DropHint | null>(null);
  const endDrag = () => {
    setDragging(null);
    setHint(null);
  };
  const drop = (to: DockTarget) => {
    const id = dragging;
    endDrag();
    if (id) setLayout(moveTab(layout, id, to));
  };
  const hintGap = (gap: number) => {
    if (!hint || hint.gap !== gap) setHint({ gap });
  };
  const hintDock = (dock: number, at: number) => {
    if (!hint || hint.dock !== dock || hint.at !== at) setHint({ dock, at });
  };
  return { dragging, hint, setDragging, endDrag, drop, hintGap, hintDock };
}

type PanelTabsProps = {
  label: string;
  tabs: ReadonlyArray<PanelTab>;
  layout: DockLayout;
  onLayout: (layout: DockLayout) => void;
  render: (id: string) => Children;
  foot?: Children;
  footFolded?: Children;
  // Over the docks, for all of them: what the tabs' acts land on (a ScopeRow).
  head?: Children;
  // One dock open at a time, the others folded to their strips (lib/low_window.ts).
  oneOpen?: boolean;
  className?: string;
};

export function PanelTabs({ label, tabs, layout, onLayout, render, foot = null, footFolded = null, head = null, oneOpen = false, className = "" }: PanelTabsProps): JSX.Element {
  const byId = indexById(tabs);
  const setLayout = (next: DockLayout) => onLayout(conformDocks(next, tabs.map((tab) => tab.id), layout));
  const drag = useTabDrag(layout, setLayout);
  const [menu, setMenu] = useState<TabMenu | null>(null);
  const docksRef = useRef<HTMLDivElement | null>(null);
  const isSolo = (id: string) => !!byId.get(id)?.solo;
  if (layout.folded) {
    return <FoldedPanel label={label} tabs={tabs} className={className} footFolded={footFolded}
      onUnfold={() => setLayout({ ...layout, folded: false })} onShow={(id) => setLayout(showTab(layout, id, isSolo(id)))} />;
  }
  const laid = laidOut(layout, oneOpen);
  const alone = soloDock(layout);
  const gap = (place: number) => (
    <DockGap key={"gap" + place} place={place} layout={laid} isDragging={!!drag.dragging}
      isDropTarget={!!drag.hint && drag.hint.gap === place} docksRef={docksRef} onLayout={setLayout}
      onHint={() => drag.hintGap(place)} onDrop={() => drag.drop({ newDock: place })} />
  );
  const pickFromMenu = (id: string, pick: string) => {
    const next = pickedFromDockMenu(layout, id, pick, oneOpen);
    if (next !== layout) setLayout(next);
  };
  return (
    <div class={"ptabs" + (drag.dragging ? " dragging" : "") + (className ? " " + className : "")} aria-label={label}>
      {head}
      <div class="ptabs-docks" ref={docksRef}>
        {laid.docks.flatMap((dock, place) => (alone >= 0 && place !== alone ? [] : [
          alone < 0 && gap(place),
          <DockView key={dock.tabs.join(",")} dock={dock} place={place} byId={byId} render={render}
            dragging={drag.dragging} hint={drag.hint && drag.hint.dock === place ? drag.hint.at : null}
            waiting={alone >= 0 ? layout.docks.length : 0} onBack={() => setLayout(backToDocks(layout))}
            onPick={(id) => setLayout(pickedTab(layout, place, id, isSolo(id)))}
            onFold={() => setLayout(foldedDock(layout, place, oneOpen))}
            onFoldPanel={() => setLayout({ ...layout, folded: true })}
            onMenu={(id, at) => setMenu({ id, at })} onDragStart={drag.setDragging} onDragEnd={drag.endDrag}
            onHint={(at) => drag.hintDock(place, at)} onDrop={(at) => drag.drop({ dock: place, at })} />,
        ]))}
        {alone < 0 && gap(layout.docks.length)}
      </div>
      {foot}
      {menu && byId.has(menu.id) && (
        <ContextMenu at={menu.at} label={t("{name} tab", { name: byId.get(menu.id)?.label || menu.id })}
          items={dockMenuItems(laid, menu.id, isSolo(menu.id))} onPick={(pick: string) => pickFromMenu(menu.id, pick)} onClose={() => setMenu(null)} />
      )}
    </div>
  );
}

type ScopeRowProps<T extends string> = {
  label: string;
  lead?: string;
  value: T;
  options: ReadonlyArray<Segment>;
  onChange: (value: T) => void;
};

// The head of a tab, or of a whole panel (PanelTabs' `head`), that acts on frames: a word ("work on",
// "copy to") and what it acts on.
export function ScopeRow<T extends string>({ label, lead = "", value, options, onChange }: ScopeRowProps<T>): JSX.Element {
  return (
    <div class="ptabs-scope">
      {lead && <span class="ptabs-scope-lead">{lead}</span>}
      <Segmented className="ptabs-scope-seg" label={label} value={value} options={options} onChange={onChange} />
    </div>
  );
}

// A small caption over a group of knobs in a tab.
export function TabCap({ children }: { children?: Children }): JSX.Element {
  return <div class="tab-cap">{children}</div>;
}
