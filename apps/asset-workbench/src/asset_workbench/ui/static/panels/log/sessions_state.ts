// The dock's sessions tab (sessions.tsx): the list for its filters, one session's turns, the
// board names a chat's row says, and how a session's figures read.

import * as api from "../../lib/api.js";
import { useAnswer } from "../../lib/hooks.js";
import { errorText } from "../../lib/i18n.js";

export type AgentSession = Schema<"AgentSession">;
export type AgentTurn = Schema<"AgentTurn">;
export type SessionKind = "all" | "chat" | "mcp";
export type SessionQuery = { kind: SessionKind; project: string | null; q: string };

// The sessions for these filters, newest first, or why they could not be read; `reload()` reads
// them again (after one was removed).
export function useSessions({ kind, project, q }: SessionQuery) {
  const sessions = useAnswer(() => api.agent.sessions({ kind: kind === "all" ? null : kind, project, q: q || null })
    .then((answer) => answer.sessions), [kind, project, q]);
  return { sessions: sessions.answer, failed: sessions.error && errorText(sessions.error), reload: sessions.reload };
}

// One session with its turns, oldest first; null while it is read.
export function useSession(id: string) {
  const turns = useAnswer(() => api.agent.session(id).then((answer) => answer.turn_list), [id]);
  return { turns: turns.answer, failed: turns.error && errorText(turns.error), reload: turns.reload };
}

// The open project's boards by id, so a chat's row says which board it was on. A list that cannot
// be read leaves the rows without a board's name, which they draw without.
export function useBoardNames(project: string | null): Record<string, string> {
  const [names] = useAnswer(() => project ? api.board.boards()
    .then((answer) => Object.fromEntries(answer.boards.map((board) => [board.id, board.name]))) : null, [project]);
  return names ?? {};
}
