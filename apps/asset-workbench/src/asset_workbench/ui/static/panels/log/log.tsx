// The log dock along the bottom of the stage, in three tabs (docs/adr/0001, canvas 1B):
// - trail: the audit trail, live (trail.tsx);
// - sessions: what agents did, each board chat and each MCP agent a session (sessions.tsx);
// - usage: the tokens the models used, by day, provider, use, model and project (usage.tsx).
// The dock is resized from its top edge and collapses to one line (the trail's newest entry). Its
// button in the title bar is off until settings › log turns it on, and opens it on the tab it was
// last on. The bar counts the tokens the models used today (audit.sqlite3's token_use), added to
// as calls end; that count opens usage. Its state is log_state.ts, what it works out log_model.ts.

import type { ComponentChildren, JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { usePref } from "../../lib/prefs.js";
import { Tabs } from "../../ui/tabs.js";
import { IconChart, IconChevronDown, IconHistory, IconTerminal, IconX } from "../../ui/icons.js";
import { IconButton } from "../../ui/icon_button.js";
import type { IconProps } from "../../ui/icons.js";
import { clamp, countText } from "../../lib/format.js";
import { dragOnWindow } from "../../lib/pointer.js";
import { useExit } from "../../ui/drawer.js";
import { tailAudit } from "./log_model.js";
import { useLogFilters, useTokensToday } from "./log_state.js";
import { CollapsedTrail, Trail } from "./trail.js";
import { Sessions } from "./sessions.js";
import { Usage } from "./usage.js";
import { t, tw, w } from "../../lib/i18n.js";

const MIN_HEIGHT = 140;

type DockTab = "trail" | "sessions" | "usage";
// Each tab: its icon, its name and what it holds (a tab's tooltip), marked words drawn with tw().
const DOCK_TABS: [DockTab, (props: IconProps) => JSX.Element, string, string][] = [
  ["trail", IconTerminal, w("trail"), w("every change, call and warning, as it happens")],
  ["sessions", IconHistory, w("sessions"), w("what each board chat and each agent did")],
  ["usage", IconChart, w("usage"), w("the tokens the models used, and about what they cost")],
];
const isDockTab = (value: unknown): value is DockTab => DOCK_TABS.some(([id]) => id === value);

// The title bar's count of errors written while the dock is closed. Tails the trail only while
// the button is shown and the dock is shut; opening the dock clears it.
export function useLogErrors(isEnabled: boolean, isOpen: boolean): number {
  const [errors, setErrors] = useState(0);
  useEffect(() => { if (isOpen) setErrors(0); }, [isOpen]);
  useEffect(() => {
    if (!isEnabled || isOpen) return undefined;
    const source = tailAudit((entry) => { if (entry.level === "error") setErrors((count) => count + 1); });
    return () => source && source.close();
  }, [isEnabled, isOpen]);
  return errors;
}

// onOpenBoard(boardId)  a session's "open the board"
type LogDockProps = { open?: boolean; project: string | null; onClose: () => void; onOpenBoard: (boardId: string) => void };

// The dock is drawn while `open` and slides up from the stage's foot as it opens; closed, it
// slides back down before it goes (the shared Drawer's timing, `useExit`). It slides over the page,
// which gives up its room only once it is covered (`dock-in`), so no bare ground shows between.
// Open when the page loads (it was left open), it is simply there: only an opening slides.
export function LogDock({ open = true, project, onClose, onOpenBoard }: LogDockProps): JSX.Element | null {
  const { shown, leaving } = useExit(open);
  const wasLoadedOpen = useRef(open);
  if (!open) wasLoadedOpen.current = false;
  return shown
    ? <Dock project={project} onClose={onClose} onOpenBoard={onOpenBoard} isLeaving={leaving} isStill={wasLoadedOpen.current} />
    : null;
}

type DockBarProps = {
  tab: DockTab;
  onTab: (tab: DockTab) => void;
  today: ReturnType<typeof useTokensToday>;
  isProject: boolean;
  onCollapse: () => void;
  onClose: () => void;
  children: ComponentChildren;
};

type TabNameProps = { Icon: (props: IconProps) => JSX.Element; name: string; title: string };

// A tab's icon and name, its tooltip what it holds.
function TabName({ Icon, name, title }: TabNameProps): JSX.Element {
  return <span class="set-nav-it" title={tw(title)}><Icon size="sm" /><span class="set-nav-name">{tw(name)}</span></span>;
}

type TokensProps = Pick<DockBarProps, "today" | "isProject"> & { onOpen: () => void };

// Today's tokens, "–" until they are counted: its room is held from the start (`.log-tokens`), so
// the bar never takes a second row as the count arrives.
function TokensToday({ today, isProject, onOpen }: TokensProps): JSX.Element {
  const title = !today ? t("tokens today") : isProject
    ? t("tokens the models used today in this game: {n} calls", { n: today.calls })
    : t("tokens the models used today: {n} calls", { n: today.calls });
  return (
    <button type="button" class="log-tokens" onClick={onOpen} title={title}>
      {t("{in} in · {out} out", { in: today ? countText(today.tokens_in) : "–", out: today ? countText(today.tokens_out) : "–" })} <span class="dim">{t("tokens today")}</span>
    </button>
  );
}

// The bar: the tabs, the open tab's own controls, today's tokens, collapse and close.
function DockBar({ tab, onTab, today, isProject, onCollapse, onClose, children }: DockBarProps): JSX.Element {
  const tabs = DOCK_TABS.map(([id, Icon, name, title]) => {
    const label = <TabName Icon={Icon} name={name} title={title} />;
    return [id, label] as const;
  });
  return (
    <div class="log-bar">
      <Tabs label={t("the dock shows")} className="dock-tabs" tabs={tabs} value={tab} onChange={(id) => isDockTab(id) && onTab(id)} />
      {children}
      <span class="grow"></span>
      <span class="log-bar-end">
        <TokensToday today={today} isProject={isProject} onOpen={() => onTab("usage")} />
        <IconButton icon={IconChevronDown} label={t("collapse the log to one line")} onClick={onCollapse} />
        <IconButton icon={IconX} label={t("close the log")} onClick={onClose} />
      </span>
    </div>
  );
}

// Dragging the top edge sets the height, kept for next time.
function useDockHeight() {
  const [height, setHeight] = usePref("log.height", 300, { scope: "global", valid: (value) => typeof value === "number" });
  const handleGrip = (down: PointerEvent): void => {
    down.preventDefault();
    const startY = down.clientY;
    const startHeight = height;
    const max = Math.round(window.innerHeight * 0.75);
    dragOnWindow((event) => setHeight(clamp(startHeight + startY - event.clientY, MIN_HEIGHT, max)));
  };
  return { height, handleGrip };
}

type DockProps = { project: string | null; onClose: () => void; onOpenBoard: (boardId: string) => void; isLeaving: boolean; isStill: boolean };

function Dock({ project, onClose, onOpenBoard, isLeaving, isStill }: DockProps): JSX.Element {
  const [isCollapsed, setCollapsed] = usePref("log.collapsed", false, { scope: "global" });
  const [tab, setTab] = usePref<DockTab>("log.tab", "trail", { scope: "global", valid: isDockTab });
  const { height, handleGrip } = useDockHeight();
  const filters = useLogFilters(project);
  const counted = filters.filters.project || "";
  const today = useTokensToday(counted);
  // Folded to its line or opened from it, the dock is already there: it changes in place.
  const hasFolded = useRef(false);
  const fold = (next: boolean): void => { hasFolded.current = true; setCollapsed(next); };
  const motion = isLeaving ? " leaving" : isStill || hasFolded.current ? " still" : "";
  if (isCollapsed) return <CollapsedTrail filters={filters.filters} className={motion} onOpen={() => fold(false)} />;
  const bar = (controls: ComponentChildren): JSX.Element => (
    <DockBar tab={tab} onTab={setTab} today={today} isProject={!!counted}
      onCollapse={() => fold(true)} onClose={onClose}>{controls}</DockBar>
  );
  // A session's turn, found in the trail by the request it was made in.
  const findInTrail = (text: string): void => { filters.find(text); setTab("trail"); };
  return (
    <section class={"log-dock" + motion} aria-label={t("log")} style={{ "--dock-h": height + "px" }}>
      <div class="log-grip" role="separator" aria-orientation="horizontal" aria-label={t("resize the log")} onPointerDown={handleGrip}></div>
      {tab === "trail" && <Trail filters={filters} project={project} bar={bar} />}
      {tab === "sessions" && <Sessions filters={filters} project={project} bar={bar} onTrail={findInTrail} onOpenBoard={onOpenBoard} />}
      {tab === "usage" && <Usage filters={filters} project={project} bar={bar} />}
    </section>
  );
}
