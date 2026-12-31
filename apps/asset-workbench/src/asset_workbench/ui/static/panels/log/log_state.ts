// The log dock's state (log.tsx): its filters (kept as preferences, the search after a pause),
// the rows (the history, then the live tail), today's tokens, and holding the tail.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { useTypedQuery } from "../../lib/hooks.js";
import { useBanner } from "../../ui/banner.js";
import * as api from "../../lib/api.js";
import { usePref } from "../../lib/prefs.js";
import { RANK, SOURCES, detailOf, filterQuery, passes, tailAudit } from "./log_model.js";
import type { AuditEntry, Level, LogFilters, Source } from "./log_model.js";

const PAGE = 200;
// The dock keeps this many rows; older ones come back by scrolling up.
const KEEP = 2000;

// The filters, each kept for next time but the words searched (asked a pause after typing).
export function useLogFilters(project: string | null) {
  const [level, setLevel] = usePref<Level>("log.level", "info", { scope: "global", valid: (value) => typeof value === "string" && value in RANK });
  const [sources, setSources] = usePref<Source[]>("log.sources", SOURCES, { scope: "global", valid: Array.isArray });
  const [scope, setScope] = usePref("log.scope", "project", { scope: "global" });
  const { typed, setTyped, q, searchNow } = useTypedQuery();
  const filters: LogFilters = { level, sources, project: scope === "project" ? project : null, q };
  // Finding a request's or a job's entries searches its id at once.
  return { filters, level, setLevel, sources, setSources, scope, setScope, typed, setTyped, find: searchNow };
}

// The history for these filters, then the live tail from where it ends; while the tail is held
// (`isHeldRef`), what arrives is counted. `older()` pages back, keeping the list where it was.
// Until the history is read (`isRead`) the rows are the last filters' ones, or none: no row is not
// yet "nothing logged".
export function useLogRows(filters: LogFilters, isHeldRef: { current: boolean }, listRef: { current: HTMLDivElement | null }) {
  const showBanner = useBanner();
  const [rows, setRows] = useState<AuditEntry[]>([]);
  const [isRead, setRead] = useState(false);
  const [hasMore, setMore] = useState(true);
  const [waiting, setWaiting] = useState(0);
  const [isLive, setLive] = useState(false);
  // Which filters the rows are for (a page asked under others is dropped), and a page on its way
  // (one scroll asks once).
  const generation = useRef(0);
  const isPaging = useRef(false);
  useEffect(() => {
    let source: EventSource | null = null;
    let isGone = false;
    generation.current += 1;
    isPaging.current = false;
    setRead(false);
    setWaiting(0);
    setLive(false);
    api.audit.list({ ...filterQuery(filters), limit: PAGE }).then((page) => {
      if (isGone) return;
      setRows(page.entries.slice().reverse());
      setRead(true);
      setMore(page.entries.length === PAGE);
      source = tailAudit((entry) => {
        if (!passes(entry, filters)) return;
        if (isHeldRef.current) setWaiting((count) => count + 1);
        setRows((now) => (now.length >= KEEP ? [...now.slice(now.length - KEEP + 1), entry] : [...now, entry]));
      }, { after: page.last_id, onLive: setLive });
    }).catch((error) => {
      if (isGone) return;
      setRows([]);
      setRead(true);
      showBanner.error(error);
    });
    return () => { isGone = true; if (source) source.close(); };
  }, [JSON.stringify(filters)]);
  const older = (): void => {
    if (!isRead || !hasMore || !rows.length || isPaging.current) return;
    isPaging.current = true;
    const asked = generation.current;
    const list = listRef.current;
    const before = list ? list.scrollHeight : 0;
    api.audit.list({ ...filterQuery(filters), limit: PAGE, before_id: rows[0].id }).then((page) => {
      if (asked !== generation.current) return;
      setMore(page.entries.length === PAGE);
      setRows((now) => [...page.entries.slice().reverse(), ...now]);
      requestAnimationFrame(() => { if (list) list.scrollTop += list.scrollHeight - before; });
    }).catch((error) => showBanner.error(error)).finally(() => { if (asked === generation.current) isPaging.current = false; });
  };
  return { rows, isRead, waiting, setWaiting, isLive, older };
}

type TokensToday = Answer<"auditTokens">["today"];

// Today's tokens for the project (or all, `counted` empty): counted on the server, then added to
// as calls end. A new day starts again from what the server counts.
export function useTokensToday(counted: string): TokensToday | null {
  const [today, setToday] = useState<TokensToday | null>(null);
  useEffect(() => {
    let isGone = false;
    setToday(null);
    // Today's count unread stays "–"; the calls that end from now on still add to it.
    api.audit.tokens({ days: 1, project: counted || null }).then((tokens) => { if (!isGone) setToday(tokens.today); }).catch(() => {});
    const source = tailAudit((entry) => {
      const detail = detailOf(entry);
      if (entry.source !== "llm" || detail.tokens_in == null || (counted && entry.project !== counted)) return;
      const tokensIn = detail.tokens_in;
      setToday((now) => now && {
        ...now, calls: now.calls + 1, tokens_in: now.tokens_in + tokensIn, tokens_out: now.tokens_out + (detail.tokens_out ?? 0),
      });
    });
    return () => { isGone = true; if (source) source.close(); };
  }, [counted]);
  return today;
}

// Whether the tail is held (scrolled up, or ❚❚), with a ref for the live listener, which is put
// back only after the next paint.
export function useHeld() {
  const [isHeld, setHeld] = useState(false);
  const isHeldRef = useRef(false);
  isHeldRef.current = isHeld;
  return { isHeld, setHeld, isHeldRef };
}
