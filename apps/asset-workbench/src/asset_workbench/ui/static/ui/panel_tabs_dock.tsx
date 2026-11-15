// One dock of a panel of tabs (ui/panel_tabs.tsx): its strip (the tabs that fit, » for the rest,
// the fold buttons, or the way back while it has the column to itself) and its active tab's body. The tabs that do not fit are measured here.

import type { JSX, RefObject } from "preact";
import { useLayoutEffect, useRef, useState } from "../vendor/hooks.module.js";
import { t } from "../lib/i18n.js";
import { MenuButton } from "./menus.js";
import { IconChevronDown, IconChevronRight, IconChevronUp } from "./icons.js";
import type { Dock, PanelTab } from "./panel_tabs_layout.js";

const DRAG_TYPE = "text/x-panel-tab";
// Room kept for the » button when some tabs do not fit.
const MORE_ROOM = 40;

type Point = { x: number; y: number };

// How many of `tabs` fit on the strip beside its tools, from the widths each had when it was last
// drawn there (`widths`, kept between draws); at least one.
function countFitting(tabs: string[], widths: Record<string, number>, room: number): number {
  let used = 0;
  let fitting = 0;
  for (const id of tabs) {
    if (used + widths[id] > room) break;
    used += widths[id];
    fitting++;
  }
  while (fitting < tabs.length && fitting > 1 && used + MORE_ROOM > room) used -= widths[tabs[--fitting]];
  return Math.max(1, fitting);
}

// How many tabs fit on the strip, measured again whenever the strip changes size or its tools do
// (`tools`: what decides which tools are drawn).
function useFittingTabs(
  tabs: string[],
  stripRef: RefObject<HTMLElement | null>,
  toolsRef: RefObject<HTMLElement | null>,
  tools: number,
): number {
  const widths = useRef<Record<string, number>>({});
  const [fitting, setFitting] = useState(tabs.length);
  useLayoutEffect(() => {
    const strip = stripRef.current;
    if (!strip) return undefined;
    const measure = () => {
      strip.querySelectorAll<HTMLElement>("[data-tab]").forEach((element) => {
        const id = element.dataset.tab;
        if (id) widths.current[id] = element.offsetWidth;
      });
      if (tabs.some((id) => !(id in widths.current))) return setFitting(tabs.length);
      const room = strip.clientWidth - (toolsRef.current ? toolsRef.current.offsetWidth : 0);
      setFitting(countFitting(tabs, widths.current, room));
    };
    measure();
    if (typeof ResizeObserver === "undefined") return undefined;
    const watch = new ResizeObserver(measure);
    watch.observe(strip);
    return () => watch.disconnect();
  }, [tabs.join(","), tools]);
  return fitting;
}

// The tabs on the strip: the first `fitting`, with the active one always there, in the last place
// that fits when it would not be.
function tabsOnStrip(dock: Dock, fitting: number): string[] {
  const shown = dock.tabs.slice(0, fitting);
  return shown.includes(dock.active) ? shown : [...shown.slice(0, Math.max(0, fitting - 1)), dock.active];
}

// Where a dragged tab would land among the tabs shown, by the pointer's x.
function dropPlace(event: DragEvent, strip: HTMLElement | null, tabs: string[]): number {
  for (const element of strip ? strip.querySelectorAll<HTMLElement>("[data-tab]") : []) {
    const box = element.getBoundingClientRect();
    if (event.clientX < box.left + box.width / 2) return tabs.indexOf(element.dataset.tab || "");
  }
  return tabs.length;
}

type DockTabProps = {
  info: PanelTab;
  isActive: boolean;
  isMoving: boolean;
  isDropBefore: boolean;
  onPick: (id: string) => void;
  onKeyDown: (event: KeyboardEvent) => void;
  onMenu: (id: string, at: Point) => void;
  onDragStart: (id: string) => void;
  onDragEnd: () => void;
};

function DockTab({ info, isActive, isMoving, isDropBefore, onPick, onKeyDown, onMenu, onDragStart, onDragEnd }: DockTabProps): JSX.Element {
  const id = info.id;
  const handleDragStart = (event: DragEvent) => {
    if (event.dataTransfer) {
      event.dataTransfer.setData(DRAG_TYPE, id);
      event.dataTransfer.effectAllowed = "move";
    }
    onDragStart(id);
  };
  return (
    <button type="button" role="tab" data-tab={id} draggable={true}
      class={"ptabs-tab" + (isActive ? " on" : "") + (isMoving ? " moving" : "") + (isDropBefore ? " drop-before" : "")}
      aria-selected={isActive} tabindex={isActive ? 0 : -1}
      title={[info.title, info.dotTitle].filter(Boolean).join(" · ") || undefined}
      onClick={() => onPick(id)} onKeyDown={onKeyDown}
      onContextMenu={(event) => { event.preventDefault(); onMenu(id, { x: event.clientX, y: event.clientY }); }}
      onDragStart={handleDragStart} onDragEnd={onDragEnd}>
      {info.label}{info.dot && <span class={"ptabs-dot " + info.dot} aria-hidden="true"></span>}
    </button>
  );
}

type DockToolsProps = {
  isFolded: boolean;
  isFirst: boolean;
  waiting: number;
  toolsRef: RefObject<HTMLSpanElement | null>;
  onFold: () => void;
  onFoldPanel: () => void;
  onBack: () => void;
};

// The strip's end: fold this dock, and on the first dock fold the whole panel. A dock with the
// column to itself has the way back there instead (its menu still folds the panel): `waiting`
// docks share the column again.
function DockTools({ isFolded, isFirst, waiting, toolsRef, onFold, onFoldPanel, onBack }: DockToolsProps): JSX.Element {
  const foldLabel = isFolded ? t("unfold this dock") : t("fold this dock");
  return (
    <span class="ptabs-tools" ref={toolsRef}>
      {waiting > 0
        ? <button type="button" class="btn text small ptabs-back" title={t("the other docks come back as they were")} onClick={onBack}>
          {waiting === 2 ? t("back to two docks") : t("back to {n} docks", { n: waiting })}</button>
        : <button type="button" class="ptabs-fold" title={foldLabel} aria-label={foldLabel} aria-expanded={!isFolded} onClick={onFold}>
          {isFolded ? <IconChevronDown size="sm" /> : <IconChevronUp size="sm" />}
        </button>}
      {isFirst && waiting === 0 && (
        <button type="button" class="ptabs-fold" title={t("fold the panel to icons")}
          aria-label={t("fold the panel to icons")} onClick={onFoldPanel}><IconChevronRight size="sm" /></button>
      )}
    </span>
  );
}

export type DockViewProps = {
  dock: Dock;
  place: number;
  byId: Map<string, PanelTab>;
  render: (id: string) => Children;
  dragging: string | null;
  hint: number | null | undefined;
  // How many docks the panel has while this one has the column to itself; 0 while they share it.
  waiting?: number;
  onBack?: () => void;
  onPick: (id: string) => void;
  onFold: () => void;
  onFoldPanel: () => void;
  onMenu: (id: string, at: Point) => void;
  onDragStart: (id: string) => void;
  onDragEnd: () => void;
  onHint: (at: number) => void;
  onDrop: (at: number) => void;
};

// What the strip hears from a focused tab: the menu key (or shift+F10) opens its menu, ← → pick the next.
function tabKeyHandler(shown: string[], stripRef: RefObject<HTMLElement | null>, onPick: DockViewProps["onPick"], onMenu: DockViewProps["onMenu"]) {
  return (event: KeyboardEvent, id: string) => {
    if (event.key === "ContextMenu" || (event.key === "F10" && event.shiftKey)) {
      event.preventDefault();
      const box = (event.currentTarget as HTMLElement).getBoundingClientRect();
      onMenu(id, { x: box.left, y: box.bottom });
      return;
    }
    const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    event.preventDefault();
    const next = shown[(shown.indexOf(id) + step + shown.length) % shown.length];
    onPick(next);
    stripRef.current?.querySelector<HTMLElement>(`[data-tab="${next}"]`)?.focus();
  };
}

export function DockView(props: DockViewProps): JSX.Element {
  const { dock, place, byId, render, dragging, hint, waiting = 0, onPick, onMenu, onHint, onDrop } = props;
  const stripRef = useRef<HTMLDivElement | null>(null);
  const toolsRef = useRef<HTMLSpanElement | null>(null);
  const shown = tabsOnStrip(dock, useFittingTabs(dock.tabs, stripRef, toolsRef, waiting));
  const rest = dock.tabs.filter((id) => !shown.includes(id));
  const handleKeys = tabKeyHandler(shown, stripRef, onPick, onMenu);
  const handleDragOver = (event: DragEvent) => {
    if (!dragging) return;
    event.preventDefault();
    onHint(dropPlace(event, stripRef.current, dock.tabs));
  };
  const handleDrop = (event: DragEvent) => {
    event.preventDefault();
    onDrop(dropPlace(event, stripRef.current, dock.tabs));
  };
  return (
    <section class={"ptabs-dock" + (dock.folded ? " folded" : "") + (waiting ? " solo" : "")} data-dock={place}
      style={dock.folded ? "" : `flex: ${dock.grow || 1} 1 0`}>
      <div class={"ptabs-strip" + (hint === dock.tabs.length ? " drop-end" : "")} ref={stripRef}
        role="tablist" aria-label={t("dock {n}", { n: place + 1 })} onDragOver={handleDragOver} onDrop={handleDrop}>
        {shown.map((id) => {
          const info = byId.get(id);
          return info && (
            <DockTab key={id} info={info} isActive={id === dock.active} isMoving={dragging === id}
              isDropBefore={hint === dock.tabs.indexOf(id)} onPick={onPick} onKeyDown={(event) => handleKeys(event, id)}
              onMenu={onMenu} onDragStart={props.onDragStart} onDragEnd={props.onDragEnd} />
          );
        })}
        {rest.length > 0 && (
          <MenuButton className="ptabs-more" label={`» ${rest.length}`} title={t("the tabs that do not fit")}
            items={rest.map((id) => ({ id, label: byId.get(id)?.label || id, desc: byId.get(id)?.dotTitle }))} onPick={onPick} />
        )}
        <DockTools isFolded={!!dock.folded} isFirst={place === 0} waiting={waiting} toolsRef={toolsRef}
          onFold={props.onFold} onFoldPanel={props.onFoldPanel} onBack={() => props.onBack?.()} />
      </div>
      {!dock.folded && (
        <div class="ptabs-body" role="tabpanel" aria-label={byId.get(dock.active)?.label} data-body={dock.active}>
          {render(dock.active)}
        </div>
      )}
    </section>
  );
}
