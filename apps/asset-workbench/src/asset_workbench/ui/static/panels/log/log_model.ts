// What the log dock (log.tsx) works out without drawing: which live entries pass its filters, the
// query its history is asked with, the live tail of the trail, and how its numbers read.

import * as api from "../../lib/api.js";
import { countText, durationText, timeText } from "../../lib/format.js";
import { t, w } from "../../lib/i18n.js";

export type AuditEntry = Schema<"AuditEntry">;
export type Level = AuditEntry["level"];
export type Source = AuditEntry["source"];
// What the server writes into an entry's detail, by source; any of it may be missing.
export type EntryDetail = {
  model?: string;
  tokens_in?: number | null;
  tokens_out?: number;
  logger?: string;
  path?: string;
  body?: string;
  error?: string;
  traceback?: string;
};
export type LogFilters = { level: Level; sources: Source[]; project: string | null; q: string };

export const SOURCES: Source[] = ["request", "comfy", "llm", "job", "server"];
// Each level and its name on the bar, a marked word drawn with tw(). The sources are the trail's own
// words, shown as they are written.
export const LEVELS: [Level, string][] = [["info", w("all")], ["warn", w("warn")], ["error", w("error")]];
export const RANK: Record<Level, number> = { info: 0, warn: 1, error: 2 };

export const logTime = (at: string): string => timeText(at, { ms: true }) || at;
// The detail is the server's free-form record; the fields the dock reads are said in EntryDetail.
export const detailOf = (entry: AuditEntry): EntryDetail => (entry.detail || {}) as EntryDetail;

// Whether a live entry passes the filters the history was asked for with.
export function passes(entry: AuditEntry, { level, sources, project, q }: LogFilters): boolean {
  if (RANK[entry.level] < RANK[level]) return false;
  if (sources.length && !sources.includes(entry.source)) return false;
  if (project && entry.project !== project) return false;
  if (q) {
    const text = [entry.action, entry.target, entry.status, entry.request_id, entry.job_id, JSON.stringify(entry.detail)]
      .join(" ").toLowerCase();
    if (!text.includes(q.toLowerCase())) return false;
  }
  return true;
}

export function filterQuery({ level, sources, project, q }: LogFilters): Record<string, string | null> {
  return {
    level: level === "info" ? null : level,
    source: sources.length && sources.length < SOURCES.length ? sources.join(",") : null,
    project: project || null,
    q: q || null,
  };
}

type TailOptions = { after?: number | null; onLive?: (isLive: boolean) => void };

// The trail's entries as they are written (those after `after`, when given), each handed to
// `onEntry` parsed; `onLive(true | false)` as the stream opens and drops. Null where the browser
// has no EventSource; otherwise close what it returns.
export function tailAudit(onEntry: (entry: AuditEntry) => void, { after, onLive }: TailOptions = {}): EventSource | null {
  if (typeof EventSource === "undefined") return null;
  const source = api.audit.stream(after);
  if (onLive) {
    source.onopen = () => onLive(true);
    source.onerror = () => onLive(false);
  }
  source.addEventListener("entry", (event) => {
    let entry: AuditEntry;
    try {
      entry = JSON.parse((event as MessageEvent<string>).data); // an "entry" event is a message
    } catch (error) {
      return; // a line that is not an entry
    }
    onEntry(entry);
  });
  return source;
}

// A chat's tokens in and out; an agent's model is its own, so are its tokens.
export function tokensText(session: Schema<"AgentSession">): string {
  if (session.kind === "mcp") return t("its own");
  return `${countText(session.tokens_in)} · ${countText(session.tokens_out)}`;
}

// How long an agent's session went on: "14 min", "2 h".
export function spanText(session: Schema<"AgentSession">): string {
  return durationText(Math.max(60, (Date.parse(session.last) - Date.parse(session.started)) / 1000));
}
