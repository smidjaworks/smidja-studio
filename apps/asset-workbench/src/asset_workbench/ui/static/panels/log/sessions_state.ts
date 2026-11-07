// The dock's sessions tab (sessions.tsx): the list for its filters, one session's turns, the
// board names a chat's row says, and how a session's figures read.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { dayText, timeText } from "../../lib/format.js";
import { errorText, t } from "../../lib/i18n.js";
import { isoDay } from "../../ui/activity.js";
import { many } from "./log_model.js";

export type AgentSession = Schema<"AgentSession">;
export type AgentTurn = Schema<"AgentTurn">;
export type SessionKind = "all" | "chat" | "mcp";
export type SessionQuery = { kind: SessionKind; project: string | null; q: string };

// The sessions for these filters, newest first, or why they could not be read; `reload()` reads
// them again (after one was removed).
export function useSessions({ kind, project, q }: SessionQuery) {
  const [sessions, setSessions] = useState<AgentSession[] | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [version, setVersion] = useState(0);
  useEffect(() => {
    let isGone = false;
    setFailed(null);
    api.agent.sessions({ kind: kind === "all" ? null : kind, project, q: q || null })
      .then((answer) => { if (!isGone) setSessions(answer.sessions); })
      .catch((error) => { if (!isGone) setFailed(errorText(error)); });
    return () => { isGone = true; };
  }, [kind, project, q, version]);
  return { sessions, failed, reload: () => setVersion((now) => now + 1) };
}

// One session with its turns, oldest first; null while it is read.
export function useSession(id: string) {
  const [turns, setTurns] = useState<AgentTurn[] | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  useEffect(() => {
    let isGone = false;
    api.agent.session(id).then((answer) => { if (!isGone) setTurns(answer.turn_list); })
      .catch((error) => { if (!isGone) setFailed(errorText(error)); });
    return () => { isGone = true; };
  }, [id]);
  return { turns, failed };
}

// The open project's boards by id, so a chat's row says which board it was on.
export function useBoardNames(project: string | null): Record<string, string> {
  const [names, setNames] = useState<Record<string, string>>({});
  useEffect(() => {
    if (!project) return;
    api.board.boards().then((answer) => setNames(Object.fromEntries(answer.boards.map((board) => [board.id, board.name]))))
      .catch(() => {});
  }, [project]);
  return names;
}

// "today 17:14", "5 Nov 21:40".
export function whenText(at: string): string {
  const day = isoDay(new Date(at)) === isoDay(new Date()) ? t("today") : dayText(at);
  return `${day} ${timeText(at)}`;
}

// About what something cost: "$0.004", or "–" when nothing in it had a price.
export function costText(cost: number | null | undefined): string {
  if (!cost) return "–";
  return "$" + (cost < 0.001 ? cost.toFixed(4) : cost.toFixed(3));
}

// A chat's tokens in and out; an agent's model is its own, so are its tokens.
export function tokensText(session: AgentSession): string {
  if (session.kind === "mcp") return t("its own");
  return `${many(session.tokens_in)} · ${many(session.tokens_out)}`;
}

// How long an agent's session went on: "14 min", "2 h".
export function spanText(session: AgentSession): string {
  const minutes = Math.max(1, Math.round((Date.parse(session.last) - Date.parse(session.started)) / 60000));
  return minutes < 90 ? t("{n} min", { n: minutes }) : t("{n} h", { n: Math.round(minutes / 60) });
}
