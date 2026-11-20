// The board's chat, its state (board chat canvas 2026-11-05, 1B + 3A-C + 4B; chat.tsx draws it). A
// chat is the server's, kept per board (GET …/chat): the person's lines, and the model's words
// with a row per tool call. A turn is one watched request; while it runs the drawer shows the line
// asked and the job's rows (useJob, chat.tsx). The tools' changes reach the board through
// /sync/stream like any writer's, ringed, one undo each.
//
// With ask first on, a turn ends with a proposal: changes not made yet. They are drawn on the
// board as ghosts (`proposedOf`), each ticked; unticking one unticks the changes that need it, and
// ticking one ticks what it needs. Apply sends the ticked ones, discard none. A line sent with
// `web` may search the web, and its turn proposes as ask first does (chat_web.tsx).

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { useLatestAsk } from "../../lib/hooks.js";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import { usePref } from "../../lib/prefs.js";
import { NO_TOOLS, agentTools } from "../../lib/agent_tools.js";
import type { AgentTools } from "../../lib/agent_tools.js";
import { useProgress } from "../../state/progress.js";
import { applyOps } from "../../lib/sync/ops.js";
import type { Op } from "../../lib/sync/ops.js";
import type { BoardDoc } from "./model.js";
import { BOARD_SHAPE } from "./ink_model.js";

export type Chat = Schema<"BoardChat">;
export type ChatMessage = Schema<"BoardChatMessage">;
export type ChatCall = Schema<"BoardChatCall">;
export type ChatChange = Schema<"BoardChatChange">;
// The line being answered: what was said, and what was chosen on the board then.
export type Asked = { text: string; reads: string[]; web?: boolean };

// The progress stage a turn is filed under; the drawer reads its job's rows by it.
export const CHAT_STAGE = "board-chat";

// The model's message whose proposal waits, if the chat ends with one.
export function waitingOf(chat: Chat | null): ChatMessage | null {
  const last = chat?.messages[chat.messages.length - 1];
  return last?.proposal?.state === "waiting" ? last : null;
}

// The changes ticked off and those that need them (a change needs what makes the ids it names).
function withNeeding(changes: ReadonlyArray<ChatChange>, off: ReadonlySet<string>): Set<string> {
  const all = new Set(off);
  for (const change of changes) if (change.needs.some((call) => all.has(call))) all.add(change.call);
  return all;
}

// Ticking `call` back on ticks on what it needs, all the way down.
function withNeeded(changes: ReadonlyArray<ChatChange>, off: ReadonlySet<string>, call: string): Set<string> {
  const back = new Set(off);
  const turnOn = (id: string): void => {
    back.delete(id);
    for (const need of changes.find((change) => change.call === id)?.needs ?? []) if (back.has(need)) turnOn(need);
  };
  turnOn(call);
  return back;
}

// The board with the proposal's ticked changes drawn on it, and the ids those made (the ghosts).
export function proposedOf(doc: BoardDoc, boardId: string, changes: ReadonlyArray<ChatChange>, off: ReadonlySet<string>) {
  const kept = changes.filter((change) => change.board === boardId && !off.has(change.call));
  if (!kept.length) return { doc, ghosts: new Set<string>() };
  const ops = kept.flatMap((change) => change.ops as unknown as Op[]);
  const ghosts = new Set(ops.filter((op) => op.op === "put").map((op) => op.id as string));
  return { doc: applyOps(doc, ops, BOARD_SHAPE).doc, ghosts };
}

// The agent tools' descriptions, read once the drawer opens: null until they are (a row is
// worded from its tool's); none when they cannot be read, and a row then says its tool's name.
function useAgentTools(isOpen: boolean): AgentTools | null {
  const [tools, setTools] = useState<AgentTools | null>(null);
  useEffect(() => {
    if (isOpen && !tools) agentTools().then(setTools, () => setTools(NO_TOOLS));
  }, [isOpen]);
  return tools;
}

type Requests = { newest: () => () => boolean; pending: { current: number } };

// Only the newest request's answer is kept: an older one (ask first turned, then a line sent at
// once) may arrive after it and would put the chat back as it was. A request that changes the chat
// is pending until it answers; while one is, no other change is sent and showing the chat reads
// nothing, so a chat closed mid-turn and opened again still takes the turn's answer.
function useRequests(): Requests {
  const newest = useLatestAsk();
  const pending = useRef(0);
  return { newest, pending };
}

// The chat read each time it shows (an agent or another window may have changed it meanwhile),
// unless a change of it is on its way.
function useChatRead(boardId: string, isOpen: boolean, requests: Requests, onRead: (chat: Chat) => void, onProblem: (problem: unknown) => void): void {
  useEffect(() => {
    if (!isOpen || requests.pending.current) return;
    const isNewest = requests.newest();
    api.board.chat.read(boardId).then((next) => { if (isNewest()) onRead(next); }, (error) => { if (isNewest()) onProblem(error); });
  }, [isOpen, boardId]);
}

// The line being written, kept with the chat so pinning it (another drawer) keeps it, and the web
// chip: on until it is turned off, for every line sent meanwhile, and remembered (`board.chat.web`).
function useDraftLine() {
  const [line, setLine] = useState("");
  const [isWeb, setWeb] = usePref<boolean>("board.chat.web", false, { scope: "global", valid: (value) => typeof value === "boolean" });
  return { line, setLine, isWeb, setWeb };
}

// A request that changes the chat (ask first, its model, clear, apply, discard): one at a time,
// busy while it runs.
type Settles<T> = (isNewest: () => boolean) => (value: T) => void;

function useChange(requests: Requests, onAnswer: Settles<Chat>, onRefused: Settles<unknown>, onProblem: (problem: unknown) => void) {
  const [isChanging, setChanging] = useState(false);
  const changed = (ask: () => Promise<Chat>): void => {
    if (requests.pending.current) return;
    requests.pending.current += 1;
    setChanging(true);
    onProblem(null);
    const isNewest = requests.newest();
    ask().then(onAnswer(isNewest), onRefused(isNewest)).finally(() => { requests.pending.current -= 1; setChanging(false); });
  };
  return { isChanging, changed };
}

// A board's chat, read while the drawer is open, and every way it changes.
export function useBoardChat(boardId: string, isOpen: boolean) {
  const track = useProgress();
  const tools = useAgentTools(isOpen);
  const [chat, setChat] = useState<Chat | null>(null);
  const [asked, setAsked] = useState<Asked | null>(null);
  const [problem, setProblem] = useState<unknown>(null);
  const [off, setOff] = useState<ReadonlySet<string>>(new Set());
  const draft = useDraftLine();
  const requests = useRequests();
  useChatRead(boardId, isOpen, requests, setChat, setProblem);
  const answered = (isNewest: () => boolean) => (next: Chat): void => { if (isNewest()) { setChat(next); setOff(new Set()); } };
  // A refused change rereads the chat: an apply that failed partway kept what it had sent.
  const refused = (isNewest: () => boolean) => (error: unknown): void => {
    setProblem(error);
    // The refusal is said; a chat that cannot be read again stays as it was shown.
    api.board.chat.read(boardId).then((next) => isNewest() && setChat(next)).catch(() => {});
  };
  const { isChanging, changed } = useChange(requests, answered, refused, setProblem);
  const send = async (text: string, reads: string[], web = false): Promise<void> => {
    if (requests.pending.current) return;
    requests.pending.current += 1;
    const isNewest = requests.newest();
    setAsked({ text, reads, web });
    setProblem(null);
    try {
      answered(isNewest)(await track(t("talking to the board"), (id) => api.board.chat.talk(boardId, { text, reads, web }, id), { stage: CHAT_STAGE }));
    } catch (error) {
      setProblem(error);
      // The problem is said; a chat that cannot be read again stays as it was shown.
      api.board.chat.read(boardId).then((next) => isNewest() && setChat(next)).catch(() => {});
    } finally {
      requests.pending.current -= 1;
      setAsked(null);
    }
  };
  const changes = waitingOf(chat)?.proposal?.changes ?? [];
  const flip = (call: string): void => setOff(off.has(call) ? withNeeded(changes, off, call) : withNeeding(changes, new Set([...off, call])));
  return {
    chat, tools, asked, problem, off, changes, send, flip, ...draft,
    isAskFirst: !!chat?.ask_first,
    // A turn running, or a change of the chat on its way: the chat's controls wait for it.
    isBusy: !!asked || isChanging,
    setAskFirst: (on: boolean) => changed(() => api.board.chat.askFirst(boardId, on)),
    setModel: (model: Schema<"BoardChatModel"> | null) => changed(() => api.board.chat.model(boardId, model)),
    clear: () => changed(() => api.board.chat.clear(boardId)),
    apply: () => changed(() => api.board.chat.apply(boardId, changes.filter((change) => !off.has(change.call)).map((change) => change.call))),
    discard: () => changed(() => api.board.chat.discard(boardId)),
  };
}

export type BoardChatState = ReturnType<typeof useBoardChat>;
