// The log dock: the audit trail along the bottom of the stage, like a terminal. What changed
// (every POST/PUT/DELETE), what was sent to ComfyUI and the writer's model, the renders and
// refine steps, and the server's warnings and errors, live as they are written (server-sent
// events) and paged back from audit.sqlite3 on scroll. Filters: level, source, this project or
// all, and text. Scrolling up (or ❚❚) holds the tail; what arrives meanwhile is counted on a pill.
// A row opens in place to its detail. The dock is resized from its top edge and collapses to one
// line. Its button in the title bar is off until settings › log turns it on. The bar also counts
// the tokens the writer's model used today (audit.sqlite3's token_counts), added to as calls end.
// Its state is log_state.ts, its rows log_rows.tsx, what it works out log_model.ts.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { usePref } from "../../lib/prefs.js";
import { Segmented } from "../../ui/toggles.js";
import { TextField } from "../../ui/fields.js";
import { ChipGroup } from "../../ui/chip.js";
import { IconArrowDown, IconChevronDown, IconPause, IconPlay, IconTerminal, IconX } from "../../ui/icons.js";
import { clamp } from "../../lib/format.js";
import { dragOnWindow } from "../../lib/pointer.js";
import { EmptyState } from "../../ui/empty.js";
import { useExit } from "../../ui/drawer.js";
import { LEVELS, SOURCES, many, tailAudit } from "./log_model.js";
import type { AuditEntry } from "./log_model.js";
import { CollapsedLog, LogRow } from "./log_rows.js";
import { useHeld, useLogFilters, useLogRows, useTokensToday } from "./log_state.js";
import { t, tw } from "../../lib/i18n.js";

const MIN_HEIGHT = 140;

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

type LogDockProps = { open?: boolean; project: string | null; onClose: () => void };

// The dock is drawn while `open` and slides up from the stage's foot as it opens; closed, it
// slides back down before it goes (the shared Drawer's timing, `useExit`).
// Open when the page loads (it was left open), it is simply there: only an opening slides.
export function LogDock({ open = true, project, onClose }: LogDockProps): JSX.Element | null {
  const { shown, leaving } = useExit(open);
  const wasLoadedOpen = useRef(open);
  if (!open) wasLoadedOpen.current = false;
  return shown ? <Dock project={project} onClose={onClose} isLeaving={leaving} isStill={wasLoadedOpen.current} /> : null;
}

type Filters = ReturnType<typeof useLogFilters>;
type TokensToday = ReturnType<typeof useTokensToday>;

type LogBarProps = {
  filters: Filters;
  project: string | null;
  today: TokensToday;
  isHeld: boolean;
  isLive: boolean;
  onHold: () => void;
  onCollapse: () => void;
  onClose: () => void;
};

// The bar: live or held, the filters, today's tokens, hold or follow, collapse and close.
function LogBar({ filters, project, today, isHeld, isLive, onHold, onCollapse, onClose }: LogBarProps): JSX.Element {
  const counted = filters.filters.project || "";
  return (
    <div class="log-bar">
      <span class="log-title"><IconTerminal size="sm" />{t("log")}</span>
      <span class={"log-live" + (isHeld ? " held" : isLive ? " on" : "")}>{isHeld ? t("held") : isLive ? t("live") : "…"}</span>
      <Segmented label={t("level")} value={filters.level} onChange={filters.setLevel}
        options={LEVELS.map(([value, label]) => ({ value, label: tw(label) }))} />
      <ChipGroup label={t("sources")} className="log-sources" value={filters.sources}
        options={SOURCES.map((source) => ({ value: source, label: source, className: "log-chip log-src-" + source }))}
        onChange={(next) => filters.setSources(next.length ? next : SOURCES)} />
      <Segmented label={t("which project")} value={filters.scope} onChange={filters.setScope}
        options={[{ value: "project", label: t("this project"), disabled: !project }, { value: "all", label: t("all") }]} />
      <span class="log-search">
        <TextField label="" title={t("search the log")} value={filters.typed} placeholder={t("search action, target, error, id")}
          onInput={(e) => filters.setTyped(e.currentTarget.value)} />
      </span>
      {today && <span class="log-tokens" title={counted
        ? t("tokens the writer's model used today on this project: {n} calls", { n: today.calls })
        : t("tokens the writer's model used today: {n} calls", { n: today.calls })}>
        {t("{in} in · {out} out", { in: many(today.tokens_in), out: many(today.tokens_out) })} <span class="dim">{t("tokens today")}</span>
      </span>}
      <button type="button" class="btn tonal small" aria-pressed={isHeld}
        title={isHeld ? t("follow the newest again") : t("hold the tail where it is")} onClick={onHold}>
        {isHeld ? <><IconPlay size="sm" /> {t("follow")}</> : <><IconPause size="sm" /> {t("hold")}</>}
      </button>
      <button type="button" class="icon-btn" title={t("collapse to one line")} aria-label={t("collapse the log")} onClick={onCollapse}>
        <IconChevronDown size="md" />
      </button>
      <button type="button" class="icon-btn" title={t("close the log")} aria-label={t("close the log")} onClick={onClose}>
        <IconX size="md" />
      </button>
    </div>
  );
}

// Why the list is empty: nothing at all, or nothing in this project, or nothing that the filters let through.
function emptyTitle(isProject: boolean, isNarrowed: boolean): string {
  if (isProject) return isNarrowed ? t("nothing logged for this project that matches yet.") : t("nothing logged for this project yet.");
  return isNarrowed ? t("nothing logged that matches yet.") : t("nothing logged yet.");
}

type LogEntriesProps = { rows: AuditEntry[]; filters: Filters; openId: number | null; onOpen: (id: number | null) => void };

// The rows, one open at a time, or why there are none.
function LogEntries({ rows, filters, openId, onOpen }: LogEntriesProps): JSX.Element {
  const { level, sources, filters: asked } = filters;
  if (rows.length === 0) {
    const isNarrowed = !!(asked.q || level !== "info" || sources.length < SOURCES.length);
    return (
      <EmptyState className="log-empty" icon={IconTerminal} title={emptyTitle(!!asked.project, isNarrowed)}
        action={asked.project && <button type="button" class="btn tonal small" onClick={() => filters.setScope("all")}>{t("show all projects")}</button>}>
        {t("Saves, renders, ComfyUI and LLM calls show here as they happen. Reads are not logged.")}</EmptyState>
    );
  }
  return <>{rows.map((entry) => <LogRow key={entry.id} entry={entry} isOpen={openId === entry.id}
    onToggle={() => onOpen(openId === entry.id ? null : entry.id)} onFind={filters.find} />)}</>;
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

type DockProps = { project: string | null; onClose: () => void; isLeaving: boolean; isStill: boolean };

function Dock({ project, onClose, isLeaving, isStill }: DockProps): JSX.Element {
  const [isCollapsed, setCollapsed] = usePref("log.collapsed", false, { scope: "global" });
  const { height, handleGrip } = useDockHeight();
  const filters = useLogFilters(project);
  const { isHeld, setHeld, isHeldRef } = useHeld();
  const listRef = useRef<HTMLDivElement | null>(null);
  const { rows, waiting, setWaiting, isLive, older } = useLogRows(filters.filters, isHeldRef, listRef);
  const today = useTokensToday(filters.filters.project || "");
  // Following the tail: new rows scroll into view unless the tail is held.
  useEffect(() => {
    const list = listRef.current;
    if (list && !isHeld) list.scrollTop = list.scrollHeight;
  }, [rows, isHeld, isCollapsed]);
  const [openId, setOpenId] = useState<number | null>(null);
  // A row opened at the foot of the list brings its detail into view.
  useEffect(() => {
    if (openId == null) return;
    listRef.current?.querySelector(`[data-id="${openId}"]`)?.scrollIntoView({ block: "nearest" });
  }, [openId]);
  const resume = (): void => { setHeld(false); setWaiting(0); };
  const handleScroll = (event: Event): void => {
    const list = event.currentTarget as HTMLDivElement; // the list it is set on
    const isAtEnd = list.scrollHeight - list.scrollTop - list.clientHeight < 24;
    if (isAtEnd && isHeld) resume(); else if (!isAtEnd && !isHeld) setHeld(true);
    if (list.scrollTop < 40) older();
  };
  const motion = (isLeaving ? " leaving" : "") + (isStill ? " still" : "");
  if (isCollapsed) return <CollapsedLog rows={rows} isLive={isLive} className={motion} onOpen={() => setCollapsed(false)} />;
  return (
    <section class={"log-dock" + motion} aria-label={t("log")} style={{ height: height + "px" }}>
      <div class="log-grip" role="separator" aria-orientation="horizontal" aria-label={t("resize the log")} onPointerDown={handleGrip}></div>
      <LogBar filters={filters} project={project} today={today} isHeld={isHeld} isLive={isLive}
        onHold={() => (isHeld ? resume() : setHeld(true))} onCollapse={() => setCollapsed(true)} onClose={onClose} />
      <div class="log-list mono" ref={listRef} onScroll={handleScroll} role="log" aria-live="off">
        <LogEntries rows={rows} filters={filters} openId={openId} onOpen={setOpenId} />
      </div>
      {isHeld && waiting > 0 && <button type="button" class="log-more" onClick={resume}>{t("{n} new", { n: waiting })} <IconArrowDown size="sm" /></button>}
    </section>
  );
}
