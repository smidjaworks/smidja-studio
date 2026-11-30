// The title bar's status (canvas 2026-11-21, S3): one icon in place of a mark per service. Quiet
// while everything answers; red with a count while some need a look (a connection that does not
// answer, something behind), blue while there is news (a newer version); faint while ComfyUI is
// first asked. A press opens the status panel under it: a row per registered source
// (state/status_sources.ts, the built-in ones in app/status_feeds.ts), grouped *connections*,
// *this game*, *the app*, each with a dot, its name, a state line and one action; a service kept
// several times (ComfyUI's hosts, the LLM's connections) has a select of them under its line,
// naming the one in use and switching it.
//
// The panel is the lists' surface (`.dd-list`, fixed to the window by useAnchoredList), a
// `role=dialog` named *status*, as HelpTip's popover is: it takes the focus as it opens, Tab
// reaches each row's button, and Escape (the focus back on the icon), a press elsewhere or the
// focus leaving closes it. Not a menu: its rows hold buttons of their own.

import type { JSX, RefObject } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { t, tn } from "../lib/i18n.js";
import { openSettings } from "../lib/settings_link.js";
import { nextId, useAnchoredList } from "../ui/anchored_list.js";
import type { ListStyle } from "../ui/anchored_list.js";
import { IconActivity } from "../ui/icons.js";
import { SelectBox } from "../ui/select.js";
import { STATUS_GROUPS, statusSum, useStatusSources } from "../state/status_sources.js";
import type { StatusAction, StatusGroup, StatusSource, StatusSum } from "../state/status_sources.js";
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

// What the icon is called: how many need a look, news, being asked, or all answering.
function statusLabel({ count, tone }: StatusSum): string {
  if (count) return tn(count, "status: {n} needs a look", "status: {n} need a look");
  if (tone === "info") return t("status: something new");
  return tone === "checking" ? t("status: checking…") : t("status: all answering");
}

// Open and close, and closing on a press anywhere outside the icon and its panel.
function useStatusOpen(wrapRef: RefObject<HTMLElement | null>, popRef: RefObject<HTMLElement | null>) {
  const [isOpen, setOpen] = useState(false);
  useEffect(() => {
    if (!isOpen) return undefined;
    popRef.current?.focus({ preventScroll: true });
    const away = (event: PointerEvent) => {
      if (!wrapRef.current?.contains(event.target as Node | null)) setOpen(false);
    };
    window.addEventListener("pointerdown", away, true);
    return () => window.removeEventListener("pointerdown", away, true);
  }, [isOpen]);
  return { isOpen, setOpen };
}

export function StatusButton(): JSX.Element {
  const [id] = useState(() => nextId("status-pop"));
  const wrapRef = useRef<HTMLSpanElement | null>(null);
  const buttonRef = useRef<HTMLButtonElement | null>(null);
  const popRef = useRef<HTMLDivElement | null>(null);
  const { isOpen, setOpen } = useStatusOpen(wrapRef, popRef);
  const style = useAnchoredList(buttonRef, popRef, isOpen);
  const sources = useStatusSources();
  const sum = statusSum(sources);
  const label = statusLabel(sum);
  const handleKeyDown = (event: KeyboardEvent) => {
    if (event.key !== "Escape" || !isOpen) return;
    event.preventDefault();
    event.stopPropagation();
    setOpen(false);
    buttonRef.current?.focus();
  };
  // A row's button turning disabled while it asks drops the focus to nothing: it goes back to the
  // panel, which stays open. Focus moved elsewhere closes it.
  const handleFocusOut = (event: FocusEvent) => {
    const next = event.relatedTarget as Node | null;
    if (!isOpen) return;
    if (!next) popRef.current?.focus({ preventScroll: true });
    else if (!wrapRef.current?.contains(next)) setOpen(false);
  };
  return (
    <span class="status-wrap" ref={wrapRef} onKeyDown={handleKeyDown} onFocusOut={handleFocusOut}>
      <button type="button" ref={buttonRef} class={"icon-btn bar-icon status-btn " + sum.tone + (sum.count ? " counted" : "")}
        aria-label={label} title={label} aria-haspopup="dialog" aria-expanded={isOpen} aria-controls={id}
        onClick={() => setOpen(!isOpen)}>
        <IconActivity size="md" />
        {sum.count > 0 && <span class={"badge mini status-count " + (sum.tone === "warn" ? "warn" : "danger")} aria-hidden="true">{sum.count > 9 ? "9+" : sum.count}</span>}
      </button>
      {isOpen && <StatusPop id={id} popRef={popRef} style={style} sources={sources} onLeave={() => setOpen(false)} />}
    </span>
  );
}
