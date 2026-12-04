// The dock's sessions tab (canvas 2B): what agents did, a row each, dense like the trail's. A board
// chat is a session until it is cleared; an MCP agent's calls under one client are one until it
// was idle for 30 minutes (docs/adr/0001). A row unfolds under itself to a line per turn: what was
// said, the calls it made, how long and how many tokens, how it ended; the turn's time finds its
// lines in the trail. Then each turn's calls and transcript (a dialog), the board, and remove….

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { costText, whenText } from "../../lib/format.js";
import { usePref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import { Segmented } from "../../ui/toggles.js";
import { TextField } from "../../ui/fields.js";
import { CouldNotLoad, EmptyState, NoMatch } from "../../ui/empty.js";
import { IconChat, IconHistory, IconPlug } from "../../ui/icons.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { agentTools, NO_TOOLS } from "../../lib/agent_tools.js";
import type { AgentTools } from "../../lib/agent_tools.js";
import { t } from "../../lib/i18n.js";
import { ScopeChoice } from "./trail.js";
import type { DockBarOf, Filters } from "./trail.js";
import { useBoardNames, useSessions } from "./sessions_state.js";
import { spanText, tokensText } from "./log_model.js";
import type { AgentSession, SessionKind } from "./sessions_state.js";
import { SessionTurns, TurnsDialog } from "./sessions_turns.js";

const KINDS: SessionKind[] = ["all", "chat", "mcp"];

// The words searched, asked a pause after typing.
function useTypedQuery() {
  const [typed, setTyped] = useState("");
  const [q, setQ] = useState("");
  useEffect(() => {
    const timer = setTimeout(() => setQ(typed.trim()), 250);
    return () => clearTimeout(timer);
  }, [typed]);
  return { typed, setTyped, q };
}

type ControlsProps = {
  filters: Filters;
  project: string | null;
  kind: SessionKind;
  onKind: (kind: SessionKind) => void;
  typed: string;
  onTyped: (text: string) => void;
};

// Which kind, this project or all, and words.
function SessionControls({ filters, project, kind, onKind, typed, onTyped }: ControlsProps): JSX.Element {
  return (
    <>
      <Segmented label={t("kind")} value={kind} onChange={onKind}
        options={[{ value: "all", label: t("all") }, { value: "chat", label: t("chats") }, { value: "mcp", label: t("agents") }]} />
      <ScopeChoice filters={filters} project={project} />
      <span class="log-search">
        <TextField label="" title={t("search the sessions")} value={typed} placeholder={t("search a line, a client, a model")}
          onInput={(e) => onTyped(e.currentTarget.value)} />
      </span>
    </>
  );
}

// Where a session was, and on what: "ideas · deepseek-chat", "an agent through MCP, for 14 min".
function whereText(session: AgentSession, boards: Record<string, string>): string {
  if (session.kind === "mcp") return t("an agent through MCP, for {span}", { span: spanText(session) });
  const board = boards[session.board] || t("board {id}", { id: session.board });
  return session.model ? `${board} · ${session.model}` : board;
}

type RowProps = { session: AgentSession; boards: Record<string, string>; isOpen: boolean; onToggle: () => void };

function SessionRow({ session, boards, isOpen, onToggle }: RowProps): JSX.Element {
  const Mark = session.kind === "mcp" ? IconPlug : IconChat;
  return (
    <button type="button" class="ag-session-row" aria-expanded={isOpen} onClick={onToggle}>
      <span class="at">{whenText(session.last)}</span>
      <span class="ag-mark" title={session.kind === "mcp" ? t("an agent") : t("a board chat")}><Mark size="sm" /></span>
      <span class="ag-title">{session.title}</span>
      <span class="ag-where">{whereText(session, boards)}</span>
      <span class="n">{session.turns}</span>
      <span class="n">{session.calls}</span>
      <span class={"n" + (session.kind === "mcp" ? " none" : "")}>{tokensText(session)}</span>
      <span class={"n" + (session.cost ? "" : " none")} title={session.cost ? undefined : t("no price known")}>{costText(session.cost)}</span>
    </button>
  );
}

// The columns' heads, over the rows.
function SessionHeads(): JSX.Element {
  return (
    <div class="ag-cols" aria-hidden="true">
      <span>{t("last")}</span><span></span><span>{t("session")}</span><span>{t("where · model")}</span>
      <span class="n">{t("turns")}</span><span class="n">{t("calls")}</span><span class="n">{t("in · out")}</span><span class="n">{t("cost")}</span>
    </div>
  );
}

type SessionsProps = {
  filters: Filters;
  project: string | null;
  bar: DockBarOf;
  onTrail: (requestId: string) => void;
  onOpenBoard: (boardId: string) => void;
};

export function Sessions({ filters, project, bar, onTrail, onOpenBoard }: SessionsProps): JSX.Element {
  const [kind, setKind] = usePref<SessionKind>("log.sessions.kind", "all", { scope: "global", valid: (value) => KINDS.includes(value as SessionKind) });
  const { typed, setTyped, q } = useTypedQuery();
  const counted = filters.filters.project;
  const { sessions, failed, reload } = useSessions({ kind, project: counted, q });
  const [tools, setTools] = useState<AgentTools>(NO_TOOLS);
  // Without the tools' descriptions a call's row says the tool's name.
  useEffect(() => { agentTools().then(setTools).catch(() => {}); }, []);
  const boards = useBoardNames(project);
  const [openId, setOpenId] = useState<string | null>(null);
  const [turnsOf, setTurnsOf] = useState<AgentSession | null>(null);
  const [removing, setRemoving] = useState<AgentSession | null>(null);
  const forget = (session: AgentSession) => api.agent.forget(session.id).then(() => { setOpenId(null); reload(); });
  const actions = { tools, project, onTrail, onOpenBoard, onTurns: setTurnsOf, onRemove: setRemoving };
  return (
    <>
      {bar(<SessionControls filters={filters} project={project} kind={kind} onKind={setKind} typed={typed} onTyped={setTyped} />)}
      <div class="ag-sessions">
        <SessionList sessions={sessions} failed={failed} onRetry={reload} isNarrowed={!!q || kind !== "all"} boards={boards}
          openId={openId} onOpen={setOpenId} onClear={() => { setTyped(""); setKind("all"); }} actions={actions} />
      </div>
      {turnsOf && <TurnsDialog session={turnsOf} tools={tools} onClose={() => setTurnsOf(null)} />}
      {removing && <RemoveDialog what={removing.title} kind={t("session")}
        goes={[[t("turns"), removing.turns], [t("calls"), removing.calls]]}
        stays={t("The trail's lines and the board stay as they are.")}
        onConfirm={() => forget(removing)} onClose={() => setRemoving(null)} />}
    </>
  );
}

export type SessionActions = {
  tools: AgentTools;
  project: string | null;
  onTrail: (requestId: string) => void;
  onOpenBoard: (boardId: string) => void;
  onTurns: (session: AgentSession) => void;
  onRemove: (session: AgentSession) => void;
};

type ListProps = {
  sessions: AgentSession[] | null;
  failed: string | null;
  onRetry: () => void;
  isNarrowed: boolean;
  boards: Record<string, string>;
  openId: string | null;
  onOpen: (id: string | null) => void;
  onClear: () => void;
  actions: SessionActions;
};

// The rows, one unfolded at a time, or why there are none.
function SessionList({ sessions, failed, onRetry, isNarrowed, boards, openId, onOpen, onClear, actions }: ListProps): JSX.Element | null {
  if (failed) return <CouldNotLoad className="log-empty" title={t("the sessions could not be read")} onRetry={onRetry}>{failed}</CouldNotLoad>;
  if (!sessions) return null;
  if (!sessions.length && isNarrowed) return <NoMatch className="log-empty" title={t("no session matches")} onClear={onClear} clear={t("clear the filters")} />;
  if (!sessions.length) {
    return (
      <EmptyState className="log-empty" icon={IconHistory} title={t("no sessions yet")}>
        {t("A board's chat and an agent through MCP each make one, kept for 30 days.")}</EmptyState>
    );
  }
  return (
    <>
      <SessionHeads />
      {sessions.map((session) => (
        <div key={session.id} class="ag-session">
          <SessionRow session={session} boards={boards} isOpen={openId === session.id}
            onToggle={() => onOpen(openId === session.id ? null : session.id)} />
          {openId === session.id && <SessionTurns session={session} actions={actions} />}
        </div>
      ))}
    </>
  );
}
