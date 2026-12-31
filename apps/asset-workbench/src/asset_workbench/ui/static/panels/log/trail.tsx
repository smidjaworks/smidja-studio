// The dock's trail tab (log.tsx): the audit trail along the bottom of the stage, like a terminal.
// What changed (every POST/PUT/DELETE), what was sent to ComfyUI and the writer's model, the
// renders and refine steps, and the server's warnings and errors, live as they are written
// (server-sent events) and paged back from audit.sqlite3 on scroll. Filters: level, source, this
// project or all, and text. Scrolling up (or ❚❚) holds the tail; what arrives meanwhile is counted
// on a pill. A row opens in place to its detail.

import type { ComponentChildren, JSX } from "preact";
import { useEffect, useLayoutEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { Segmented } from "../../ui/toggles.js";
import { TextField } from "../../ui/fields.js";
import { ChipGroup } from "../../ui/chip.js";
import { IconArrowDown, IconPause, IconPlay, IconTerminal } from "../../ui/icons.js";
import { EmptyState, NoMatch } from "../../ui/empty.js";
import { LEVELS, SOURCES } from "./log_model.js";
import type { AuditEntry, LogFilters } from "./log_model.js";
import { CollapsedLog, LogRow } from "./log_rows.js";
import { useHeld, useLogFilters, useLogRows } from "./log_state.js";
import { t, tw } from "../../lib/i18n.js";

export type Filters = ReturnType<typeof useLogFilters>;
// The dock's bar around a tab's own controls (log.tsx).
export type DockBarOf = (controls: ComponentChildren) => JSX.Element;

type ScopeProps = { filters: Filters; project: string | null };

// This game or all of them: one choice for the dock's three tabs.
export function ScopeChoice({ filters, project }: ScopeProps): JSX.Element {
  return (
    <Segmented label={t("which game")} value={filters.scope} onChange={filters.setScope}
      options={[{ value: "project", label: t("this game"), disabled: !project }, { value: "all", label: t("all") }]} />
  );
}

type TrailControlsProps = ScopeProps & { isHeld: boolean; isLive: boolean; onHold: () => void };

// Live or held, the filters, hold or follow.
function TrailControls({ filters, project, isHeld, isLive, onHold }: TrailControlsProps): JSX.Element {
  return (
    <>
      <span class={"log-live" + (isHeld ? " held" : isLive ? " on" : "")}>{isHeld ? t("held") : isLive ? t("live") : "…"}</span>
      <Segmented label={t("level")} value={filters.level} onChange={filters.setLevel}
        options={LEVELS.map(([value, label]) => ({ value, label: tw(label) }))} />
      <ChipGroup label={t("sources")} className="log-sources" value={filters.sources}
        options={SOURCES.map((source) => ({ value: source, label: source, className: "log-chip log-src-" + source }))}
        onChange={(next) => filters.setSources(next.length ? next : SOURCES)} />
      <ScopeChoice filters={filters} project={project} />
      <span class="log-search">
        <TextField label="" title={t("search the log")} value={filters.typed} placeholder={t("search action, target, error, id")}
          onInput={(e) => filters.setTyped(e.currentTarget.value)} />
      </span>
      <button type="button" class="btn tonal small" aria-pressed={isHeld}
        title={isHeld ? t("follow the newest again") : t("hold the tail where it is")} onClick={onHold}>
        {isHeld ? <><IconPlay size="sm" /> {t("follow")}</> : <><IconPause size="sm" /> {t("hold")}</>}
      </button>
    </>
  );
}

// The filters back as they start: every level from info, every source, no words.
function clearFilters(filters: Filters): void {
  filters.setLevel("info");
  filters.setSources(SOURCES);
  filters.find("");
}

type LogEntriesProps = { rows: AuditEntry[]; isRead: boolean; filters: Filters; openId: number | null; onOpen: (id: number | null) => void };

// The rows, one open at a time, or why there are none: the filters hide them (with the way back),
// or nothing was logged (in this game) yet. Nothing is said before the trail is read.
function LogEntries({ rows, isRead, filters, openId, onOpen }: LogEntriesProps): JSX.Element {
  const { level, sources, filters: asked } = filters;
  if (rows.length === 0) {
    if (!isRead) return <></>;
    const isNarrowed = !!(asked.q || level !== "info" || sources.length < SOURCES.length);
    if (isNarrowed) {
      return <NoMatch className="log-empty" title={asked.project ? t("nothing logged for this game matches") : t("nothing logged matches")}
        clear={t("clear the filters")} onClear={() => clearFilters(filters)} />;
    }
    return (
      <EmptyState className="log-empty" icon={IconTerminal} title={asked.project ? t("nothing logged for this game yet") : t("nothing logged yet")}
        action={asked.project && <button type="button" class="btn tonal small" onClick={() => filters.setScope("all")}>{t("show all games")}</button>}>
        {t("Saves, renders, ComfyUI and LLM calls show here as they happen. Reads are not logged.")}</EmptyState>
    );
  }
  return <>{rows.map((entry) => <LogRow key={entry.id} entry={entry} isOpen={openId === entry.id}
    onToggle={() => onOpen(openId === entry.id ? null : entry.id)} onFind={filters.find} />)}</>;
}

// Following the tail: new rows scroll into view unless the tail is held; a row opened at the foot
// of the list brings its detail into view. Before the paint, so the list never shows at its top first.
function useFollowed(listRef: { current: HTMLDivElement | null }, rows: AuditEntry[], isHeld: boolean, openId: number | null): void {
  useLayoutEffect(() => {
    const list = listRef.current;
    if (list && !isHeld) list.scrollTop = list.scrollHeight;
  }, [rows, isHeld]);
  useEffect(() => {
    if (openId == null) return;
    listRef.current?.querySelector(`[data-id="${openId}"]`)?.scrollIntoView({ block: "nearest" });
  }, [openId]);
}

type TrailProps = ScopeProps & { bar: DockBarOf };

export function Trail({ filters, project, bar }: TrailProps): JSX.Element {
  const { isHeld, setHeld, isHeldRef } = useHeld();
  const listRef = useRef<HTMLDivElement | null>(null);
  const { rows, isRead, waiting, setWaiting, isLive, older } = useLogRows(filters.filters, isHeldRef, listRef);
  const [openId, setOpenId] = useState<number | null>(null);
  useFollowed(listRef, rows, isHeld, openId);
  const resume = (): void => { setHeld(false); setWaiting(0); };
  const handleScroll = (event: Event): void => {
    const list = event.currentTarget as HTMLDivElement; // the list it is set on
    const isAtEnd = list.scrollHeight - list.scrollTop - list.clientHeight < 24;
    if (isAtEnd && isHeld) resume(); else if (!isAtEnd && !isHeld) setHeld(true);
    if (list.scrollTop < 40) older();
  };
  return (
    <>
      {bar(<TrailControls filters={filters} project={project} isHeld={isHeld} isLive={isLive}
        onHold={() => (isHeld ? resume() : setHeld(true))} />)}
      <div class="log-list mono" ref={listRef} onScroll={handleScroll} role="log" aria-live="off">
        <LogEntries rows={rows} isRead={isRead} filters={filters} openId={openId} onOpen={setOpenId} />
      </div>
      {isHeld && waiting > 0 && <button type="button" class="log-more" onClick={resume}>{t("{n} new", { n: waiting })} <IconArrowDown size="sm" /></button>}
    </>
  );
}

type CollapsedTrailProps = { filters: LogFilters; className: string; onOpen: () => void };

// The dock folded to one line: the trail's newest entry, whichever tab was open.
export function CollapsedTrail({ filters, className, onOpen }: CollapsedTrailProps): JSX.Element {
  const isHeldRef = useRef(false);
  const listRef = useRef<HTMLDivElement | null>(null);
  const { rows, isRead, isLive } = useLogRows(filters, isHeldRef, listRef);
  return <CollapsedLog rows={rows} isRead={isRead} isLive={isLive} className={className} onOpen={onOpen} />;
}
