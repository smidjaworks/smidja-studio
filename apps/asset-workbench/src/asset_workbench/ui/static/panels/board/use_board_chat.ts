// The board's chat, its state (board chat canvas 2026-11-05, 1B + 3A-C + 4B; chat.tsx draws it). A
// chat is the server's, kept per board (GET …/chat): the person's lines, and the model's words
// with a row per tool call. A turn is one watched request; while it runs the drawer shows the line
// asked and the job's rows (useJob, chat.tsx), also in an editor opened on the board meanwhile. The tools' changes reach the board through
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
import { isBoolean, usePref } from "../../lib/prefs.js";
import { useAgentTools } from "../../shared/use_agent_tools.js";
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
function waitingOf(chat: Chat | null): ChatMessage | null {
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

type Requests = { newest: () => () => boolean; pending: { current: number } };

// A request that changes the chat is pending until it answers; while one is, no other change is
// sent, and a chat already shown is not read again when it shows, so one closed mid-turn and opened
// again still takes the turn's answer. An answer that lands outdates every read asked before it
// (`newest`), which would put the chat back as it was.
function useRequests(): Requests {
  const newest = useLatestAsk();
  const pending = useRef(0);
  return { newest, pending };
}

// The chat read each time it shows (an agent or another window may have changed it meanwhile),
// unless it is shown already (`hasChat`) and a change of it is on its way.
function useChatRead(boardId: string, isOpen: boolean, hasChat: boolean, requests: Requests,
  onRead: (chat: Chat) => void, onProblem: (problem: unknown) => void): void {
  useEffect(() => {
    if (!isOpen || (hasChat && requests.pending.current)) return;
    const isNewest = requests.newest();
    api.board.chat.read(boardId).then((next) => { if (isNewest()) onRead(next); }, (error) => { if (isNewest()) onProblem(error); });
  }, [isOpen, boardId]);
}

// The line being written, kept with the chat so pinning it (another drawer) keeps it, and the web
// chip: on until it is turned off, for every line sent meanwhile, and remembered (`board.chat.web`).
function useDraftLine() {
  const [line, setLine] = useState("");
  const [isWeb, setWeb] = usePref<boolean>("board.chat.web", false, { scope: "global", valid: isBoolean });
  return { line, setLine, isWeb, setWeb };
}

// A request that changes the chat (ask first, its model, clear, apply, discard): one at a time,
// busy while it runs.
function useChange(requests: Requests, onRefused: (error: unknown) => void, onProblem: (problem: unknown) => void) {
  const [isChanging, setChanging] = useState(false);
  const changed = (ask: () => Promise<Chat>, onAnswer: (chat: Chat) => void): void => {
    if (requests.pending.current) return;
    requests.pending.current += 1;
    setChanging(true);
    onProblem(null);
    ask().then(onAnswer, onRefused).finally(() => { requests.pending.current -= 1; setChanging(false); });
  };
  return { isChanging, changed };
}

// The turns that run, by game and board. A turn outlives the editor it was asked in (another board's
// tab, another place), so the board opened again finds its turn here and takes its answer.
type Turn = { asked: Asked; answer: Promise<Chat> };
const turns = new Map<string, Turn>();

// A line sent, and the turn followed until it answers, by the editor that asked it or by one opened
// on its board meanwhile. Its job is filed under `tab`, so another board's turn is not taken for it.
function useTurn(boardId: string, requests: Requests, onAnswer: (chat: Chat) => void, onRefused: (error: unknown, asked: Asked) => void) {
  const track = useProgress();
  const [tab] = useState(() => `${api.addressGame() ?? ""}/${boardId}`);
  const [asked, setAsked] = useState<Asked | null>(() => turns.get(tab)?.asked ?? null);
  const follow = ({ asked: line, answer }: Turn): void => {
    requests.pending.current += 1;
    setAsked(line);
    answer.then(onAnswer, (error) => onRefused(error, line)).finally(() => { requests.pending.current -= 1; setAsked(null); });
  };
  useEffect(() => { const running = turns.get(tab); if (running) follow(running); }, []);
  const ask = (line: Asked): void => {
    const { text, reads, web = false } = line;
    const answer = track(t("talking to the board"), (id) => api.board.chat.talk(boardId, { text, reads, web }, id), { stage: CHAT_STAGE, tab });
    const turn = { asked: line, answer };
    const forget = (): void => { turns.delete(tab); };
    turns.set(tab, turn);
    answer.then(forget, forget);
    follow(turn);
  };
  return { tab, asked, ask };
}

// Whether the chat kept the line asked: it is the person's last one there.
const holdsLine = (chat: Chat | null, asked: Asked): boolean =>
  [...(chat?.messages ?? [])].reverse().find((message) => message.role === "you")?.text === asked.text;

// A board's chat, read while the drawer is open, and every way it changes.
export function useBoardChat(boardId: string, isOpen: boolean) {
  const tools = useAgentTools(isOpen);
  const [chat, setChat] = useState<Chat | null>(null);
  const [problem, setProblem] = useState<unknown>(null);
  const [off, setOff] = useState<ReadonlySet<string>>(new Set());
  const draft = useDraftLine();
  const requests = useRequests();
  useChatRead(boardId, isOpen, chat !== null, requests, setChat, setProblem);
  // The chat with another setting: a proposal that waits stays, and so do its ticks.
  const landed = (next: Chat): void => { requests.newest(); setChat(next); };
  // The chat past its proposal: another turn, or it was applied, discarded or cleared.
  const answered = (next: Chat): void => { landed(next); setOff(new Set()); };
  // A refused change rereads the chat: an apply that failed partway kept what it had sent. The
  // refusal is said; a chat that cannot be read again stays as it was shown. A line refused before
  // its turn began is nowhere in the chat, so it goes back into its field.
  const refused = (error: unknown, asked: Asked | null = null): void => {
    const isNewest = requests.newest();
    setProblem(error);
    api.board.chat.read(boardId).then((next) => { if (isNewest()) setChat(next); return next; }, () => null)
      .then((next) => { if (asked && !holdsLine(next, asked)) draft.setLine((now) => now || asked.text); });
  };
  const { isChanging, changed } = useChange(requests, refused, setProblem);
  const turn = useTurn(boardId, requests, answered, refused);
  const send = (text: string, reads: string[], web = false): void => {
    if (requests.pending.current) return;
    setProblem(null);
    turn.ask({ text, reads, web });
  };
  const changes = waitingOf(chat)?.proposal?.changes ?? [];
  const flip = (call: string): void => setOff(off.has(call) ? withNeeded(changes, off, call) : withNeeding(changes, new Set([...off, call])));
  return {
    chat, tools, asked: turn.asked, tab: turn.tab, problem, off, changes, send, flip, ...draft,
    isAskFirst: !!chat?.ask_first,
    // A turn running, or a change of the chat on its way: the chat's controls wait for it.
    isBusy: !!turn.asked || isChanging,
    setAskFirst: (on: boolean) => changed(() => api.board.chat.askFirst(boardId, on), landed),
    setModel: (model: Schema<"BoardChatModel"> | null) => changed(() => api.board.chat.model(boardId, model), landed),
    clear: () => changed(() => api.board.chat.clear(boardId), answered),
    apply: () => changed(() => api.board.chat.apply(boardId, changes.filter((change) => !off.has(change.call)).map((change) => change.call)), answered),
    discard: () => changed(() => api.board.chat.discard(boardId), answered),
  };
}

export type BoardChatState = ReturnType<typeof useBoardChat>;
