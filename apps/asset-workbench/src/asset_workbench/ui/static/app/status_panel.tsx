// The status panel (canvas 2026-11-21, S3; opened from the status bar's items since the desktop
// look canvas 2026-12-04, T5, which took the title bar's status icon to the window's foot): a
// row per registered source (state/status_sources.ts, the built-in ones in app/status_feeds.ts),
// grouped *connections*, *this game*, *the app*, each with a dot, its name, a state line and one action; a service kept
// several times (ComfyUI's hosts, the LLM's connections) has a select of them under its line,
// naming the one in use and switching it.
//
// The panel is the lists' surface (`.dd-list`, fixed to the window by useAnchoredList, so over
// the item when there is no room under it), a `role=dialog` named *status*, as HelpTip's popover
// is: it takes the focus as it opens, Tab reaches each row's button, and Escape (the focus back on
// the item), a press elsewhere or the focus leaving closes it. Not a menu: its rows hold buttons
// of their own.

import type { JSX, RefObject } from "preact";
import { useEffect, useRef } from "../vendor/hooks.module.js";
import { useLatest } from "../lib/hooks.js";
import { t } from "../lib/i18n.js";
import { openSettings } from "../lib/settings_link.js";
import { useAnchoredList } from "../ui/anchored_list.js";
import type { ListStyle } from "../ui/anchored_list.js";
import { SelectBox } from "../ui/select.js";
import { STATUS_GROUPS, useStatusSources } from "../state/status_sources.js";
import type { StatusAction, StatusGroup, StatusSource } from "../state/status_sources.js";
import "./status_feeds.js";

const GROUP_NAMES: Record<StatusGroup, () => string> = {
  connections: () => t("connections"), game: () => t("this game"), app: () => t("the app"),
};

type ActionButtonProps = { action: StatusAction; onLeave: () => void; className?: string };

function ActionButton({ action, onLeave, className = "" }: ActionButtonProps): JSX.Element {
  const handleClick = (): void => {
    if (action.leaves) onLeave();
    action.run();
  };
  return <button type="button" class={"btn text small " + className} disabled={action.isBusy} onClick={handleClick}>{action.label}</button>;
}

type StatusRowProps = { source: StatusSource; onLeave: () => void };

function StatusRow({ source, onLeave }: StatusRowProps): JSX.Element {
  const { name, tone, line, action, more, choice } = source;
  return (
    <div class={"status-row " + tone} role="group" aria-label={name}>
      <span class="status-dot" aria-hidden="true"></span>
      <span class="status-row-text">
        <span class="status-row-name">{name}</span>
        <span class="status-row-line">{line}{more && <> · <ActionButton action={more} onLeave={onLeave} className="status-row-more" /></>}</span>
        {choice && <SelectBox className="status-row-choice" label={choice.label} value={choice.value} options={choice.options}
          onChange={(event) => choice.onPick(event.currentTarget.value)} />}
      </span>
      {action && <ActionButton action={action} onLeave={onLeave} />}
    </div>
  );
}

type StatusPopProps = { id: string; popRef: RefObject<HTMLDivElement | null>; style: ListStyle; sources: StatusSource[]; onLeave: () => void };

function StatusPop({ id, popRef, style, sources, onLeave }: StatusPopProps): JSX.Element {
  const groups = STATUS_GROUPS.map((group) => ({ group, rows: sources.filter((source) => source.group === group) }))
    .filter(({ rows }) => rows.length > 0);
  const handleConnections = (): void => { onLeave(); openSettings("connections"); };
  return (
    <div class="dd-list status-pop" ref={popRef} id={id} style={style} tabindex={-1} role="dialog" aria-label={t("status")}>
      {groups.map(({ group, rows }) => (
        <section key={group} class="status-group" aria-label={GROUP_NAMES[group]()}>
          <h3 class="card-label">{GROUP_NAMES[group]()}</h3>
          {rows.map((source) => <StatusRow key={source.id} source={source} onLeave={onLeave} />)}
        </section>
      ))}
      <div class="status-pop-foot">
        <span class="hint">{t("checked on their own, each on its interval")}</span>
        <button type="button" class="btn text small" onClick={handleConnections}>{t("settings › connections →")}</button>
      </div>
    </div>
  );
}

// Closing on a press anywhere outside the panel and the item that opened it.
function useCloseOnPressAway(anchor: HTMLElement, popRef: RefObject<HTMLElement | null>, onClose: () => void): void {
  useEffect(() => {
    popRef.current?.focus({ preventScroll: true });
    const away = (event: PointerEvent) => {
      const target = event.target as Node | null;
      if (!popRef.current?.contains(target) && !anchor.contains(target)) onClose();
    };
    window.addEventListener("pointerdown", away, true);
    return () => window.removeEventListener("pointerdown", away, true);
  }, [anchor]);
}

type StatusPanelProps = { id: string; anchor: HTMLElement; onClose: () => void };

// The panel, open under (or over) the status bar item `anchor` that opened it.
export function StatusPanel({ id, anchor, onClose }: StatusPanelProps): JSX.Element {
  const anchorRef = useLatest<HTMLElement | null>(anchor);
  const popRef = useRef<HTMLDivElement | null>(null);
  const style = useAnchoredList(anchorRef, popRef, true);
  const sources = useStatusSources();
  useCloseOnPressAway(anchor, popRef, onClose);
  const handleKeyDown = (event: KeyboardEvent) => {
    if (event.key !== "Escape") return;
    event.preventDefault();
    event.stopPropagation();
    onClose();
    anchor.focus();
  };
  // A row's button turning disabled while it asks drops the focus to nothing: it goes back to the
  // panel, which stays open. Focus moved elsewhere closes it.
  const handleFocusOut = (event: FocusEvent) => {
    const next = event.relatedTarget as Node | null;
    if (!next) popRef.current?.focus({ preventScroll: true });
    else if (!popRef.current?.contains(next) && !anchor.contains(next)) onClose();
  };
  return (
    <div class="status-panel" onKeyDown={handleKeyDown} onFocusOut={handleFocusOut}>
      <StatusPop id={id} popRef={popRef} style={style} sources={sources} onLeave={onClose} />
    </div>
  );
}
