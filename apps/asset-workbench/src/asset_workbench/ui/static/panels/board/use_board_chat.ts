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
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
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

// A board's chat, read while the drawer is open, and every way it changes.
export function useBoardChat(boardId: string, isOpen: boolean) {
  const track = useProgress();
  const tools = useAgentTools(isOpen);
  const [chat, setChat] = useState<Chat | null>(null);
  const [asked, setAsked] = useState<Asked | null>(null);
  const [problem, setProblem] = useState<unknown>(null);
  const [off, setOff] = useState<ReadonlySet<string>>(new Set());
  // Only the newest request's answer is kept: an older one (ask first turned, then a line sent at
  // once) may arrive after it and would put the chat back as it was.
  const latest = useRef(0);
  const newest = () => { latest.current += 1; const asked = latest.current; return () => asked === latest.current; };
  useEffect(() => {
    const isNewest = newest();
    if (isOpen && !chat) api.board.chat.read(boardId).then((next) => isNewest() && setChat(next)).catch(setProblem);
  }, [isOpen, boardId]);
  // A refused change rereads the chat: an apply that failed partway kept what it had sent.
  const changed = (answer: Promise<Chat>): void => {
    const isNewest = newest();
    setProblem(null);
    answer.then((next) => { if (isNewest()) { setChat(next); setOff(new Set()); } }).catch((error) => {
      setProblem(error);
      api.board.chat.read(boardId).then((next) => isNewest() && setChat(next)).catch(() => {});
    });
  };
  const send = async (text: string, reads: string[], web = false): Promise<void> => {
    const isNewest = newest();
    setAsked({ text, reads, web });
    setProblem(null);
    try {
      const next = await track(t("talking to the board"), (id) => api.board.chat.talk(boardId, { text, reads, web }, id), { stage: CHAT_STAGE });
      if (isNewest()) { setChat(next); setOff(new Set()); }
    } catch (error) {
      setProblem(error);
      api.board.chat.read(boardId).then((next) => isNewest() && setChat(next)).catch(() => {});
    } finally {
      setAsked(null);
    }
  };
  const changes = waitingOf(chat)?.proposal?.changes ?? [];
  const flip = (call: string): void => setOff(off.has(call) ? withNeeded(changes, off, call) : withNeeding(changes, new Set([...off, call])));
  return {
    chat, tools, asked, problem, off, changes, send, flip,
    isAskFirst: !!chat?.ask_first,
    setAskFirst: (on: boolean) => changed(api.board.chat.askFirst(boardId, on)),
    setModel: (model: Schema<"BoardChatModel"> | null) => changed(api.board.chat.model(boardId, model)),
    clear: () => changed(api.board.chat.clear(boardId)),
    apply: () => changed(api.board.chat.apply(boardId, changes.filter((change) => !off.has(change.call)).map((change) => change.call))),
    discard: () => changed(api.board.chat.discard(boardId)),
  };
}

export type BoardChatState = ReturnType<typeof useBoardChat>;
