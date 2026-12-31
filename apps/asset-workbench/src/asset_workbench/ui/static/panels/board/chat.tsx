// The board's chat (board chat canvas 2026-11-05: 1B, 3A-C, 4B; from the bottom canvas
// 2026-11-07: C2 + D2): a sheet rising centred at the canvas' foot, opened from the board's dock
// (or alt+2), the board live above and beside it, or pinned (its head's pin, kept), a band under
// the canvas. Opening the sheet puts the focus in its line. A press on the canvas does not close the sheet: what is selected there is
// what the model reads. The person says what they want; the board's model (the writer's, set
// in settings › LLM) reads the board and changes it with the agent tools, each call a row as it is
// made, each change one undo, ringed as it lands. Pointing at a row rings its thing.
//
// What is selected on the board is what the model reads as "this" (the compose row's chips). With
// *ask first* on (the head's switch, kept per board) a turn proposes instead: its changes are drawn
// on the board as ghosts and listed ticked; the person unticks and applies, or discards. An empty
// chat offers a few starts (3A), a model that cannot call tools writes its calls instead and its turn
// says so (in place of 3B), and a refused call is a red row the model reads too (3C). A line sent
// with the "web" chip on may search the web: its turn is proposed, and the pages it found are
// links under it (chat_web.tsx). The rows, messages and the line are the shared agent log's
// (shared/agent_log.tsx). The state is use_board_chat.ts's, the unsent line too, so pinning keeps it.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { toggled } from "../../lib/collections.js";
import { errorText, t, tn, tw, w } from "../../lib/i18n.js";
import { Markdown } from "../../lib/markdown.js";
import { Drawer } from "../../ui/drawer.js";
import { PinButton } from "../../ui/pin_button.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import { Chip } from "../../ui/chip.js";
import { Check, Switch, checkedOf } from "../../ui/toggles.js";
import { IconChat, IconStop } from "../../ui/icons.js";
import { AgentCallRow, AgentCallWhat, AgentCalls, AgentCompose, AgentMessage, callEnd } from "../../shared/agent_log.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { useJob } from "../../state/progress.js";
import type { TrackedJob } from "../../state/progress.js";
import { pictureUrl } from "./model.js";
import type { BoardDoc, BoardItem } from "./model.js";
import { kindFor } from "./kinds.js";
import { useCast } from "./character.js";
import { chipName, readsSummary, scopeOf } from "./making.js";
import { callText, detailOf, isReading, ringOf, wordsOf } from "./chat_words.js";
import type { RowWords } from "./chat_words.js";
import { NO_TOOLS } from "../../lib/agent_tools.js";
import { CHAT_STAGE } from "./use_board_chat.js";
import { ChatModelChip, valueOfModel } from "./chat_model.js";
import { WebChip, WebSources } from "./chat_web.js";
import { ChatGrip, useChatHeight } from "./chat_height.js";
import type { Asked, BoardChatState, ChatCall, ChatChange, ChatMessage } from "./use_board_chat.js";

const MAX_TEXT = 4000;

// What the empty chat offers to start with: a start fills the line, and one that ends in … is for
// the person to finish.
const STARTS = [w("a few notes and a palette for a game about …"), w("group what belongs together"), w("relate the things that are about each other"), w("a note for each character")];

// open    shown or not, while it is a sheet (the Drawer slides it in and away)
// docked  pinned: a band under the canvas, drawn as long as it is pinned
// onPin   the head's pin; onClose its × (the band's unpins it)
type ChatPanelProps = {
  chat: BoardChatState;
  doc: BoardDoc;
  selection: ReadonlySet<string>;
  onSelection: (ids: ReadonlySet<string>) => void;
  onHover: (id: string | null) => void;
  open?: boolean;
  docked?: boolean;
  isPinned: boolean;
  onPin: () => void;
  onClose: () => void;
};

// Drawn all along while it is a sheet; the unsent line is the chat state's, so it survives a close
// and a pin.
export function ChatPanel(props: ChatPanelProps): JSX.Element {
  const { chat, open, docked = false, isPinned, onPin, onClose } = props;
  const { job, cancel } = useJob(CHAT_STAGE, { tab: chat.tab });
  const running = chat.asked ? job : null;
  const sheet = useChatHeight();
  return (
    <Drawer side="bottom" pressAway={false} title={t("talk to the board")} hint={headHint(chat, running)} className="bd-chat-drawer" escape={!chat.asked}
      open={open} docked={docked} closeLabel={t("close the chat")} onClose={onClose}
      grip={docked ? null : <ChatGrip sheet={sheet} />} style={docked ? undefined : sheet.style}
      actions={<ChatHeadActions chat={chat} isPinned={isPinned} onPin={onPin} />}
      foot={<ChatCompose {...props} isRunning={!!chat.asked} isOpening={!!open && !docked} onStop={() => cancel()} />}>
      <ChatLog {...props} job={running} onStart={chat.setLine} />
    </Drawer>
  );
}

function headHint(chat: BoardChatState, job: TrackedJob | null): string {
  if (chat.asked) return tn(job?.items.length ?? 0, "working · {n} call so far", "working · {n} calls so far");
  if (chat.changes.length) return tn(chat.changes.length, "{n} change waiting for you", "{n} changes waiting for you");
  return chat.isAskFirst ? t("the model proposes; nothing changes until you apply") : t("the board's model changes it with you; each change is one undo");
}

type ChatHeadProps = { chat: BoardChatState; isPinned: boolean; onPin: () => void };

// Ask first, clear (asked first), and the pin that docks the chat under the board.
function ChatHeadActions({ chat, isPinned, onPin }: ChatHeadProps): JSX.Element {
  const [isClearing, setClearing] = useState(false);
  const said = chat.chat?.messages.length ?? 0;
  return (
    <>
      <Switch label={t("ask first")} title={t("the model proposes; nothing changes until you apply")} checked={chat.isAskFirst}
        disabled={chat.isBusy || !chat.chat} onChange={(event) => chat.setAskFirst(checkedOf(event))} />
      <button type="button" class="btn text small" disabled={chat.isBusy || !said} onClick={() => setClearing(true)}>{t("clear…")}</button>
      <PinButton isPinned={isPinned} onPin={onPin} label={isPinned ? t("unpin the chat") : t("pin the chat")}
        title={isPinned ? t("unpin the chat: show it only when opened") : t("pin the chat under the board")} />
      {isClearing && <RemoveDialog title={t("clear the chat?")} action={t("clear the chat")} goes={[[t("messages"), said]]}
        stays={t("The board stays as it is.")} onConfirm={chat.clear} onClose={() => setClearing(false)} />}
    </>
  );
}

type ChatLogProps = ChatPanelProps & { job: TrackedJob | null; onStart: (line: string) => void };

// The messages, the turn running, and what went wrong; the end kept in view.
function ChatLog(props: ChatLogProps): JSX.Element {
  const { chat, doc, job } = props;
  const endRef = useRef<HTMLDivElement | null>(null);
  const messages = chat.chat?.messages ?? [];
  useEffect(() => { endRef.current?.scrollIntoView({ block: "end" }); }, [messages.length, job?.items.length, !!chat.asked]);
  if ((!chat.chat || !chat.tools) && !chat.problem) return <Loading inline>{t("reading the chat…")}</Loading>;
  if (!messages.length && !chat.asked) return <><ChatEmpty {...props} /><ChatProblem {...props} /></>;
  const words = wordsOf(chat.tools ?? NO_TOOLS, doc);
  return (
    <div class="agent-log stack">
      {messages.map((message, at) => (message.role === "you"
        ? <AgentMessage key={at} isYou>{message.text}</AgentMessage>
        : <ModelSaid key={at} message={message} words={words} props={props} />))}
      {chat.asked && <TurnRunning asked={chat.asked} isKept={isKept(chat.asked, messages)} job={job} words={words} onHover={props.onHover} />}
      <ChatProblem {...props} />
      <div ref={endRef}></div>
    </div>
  );
}

// 3A: what the chat is, and a few ways to start.
function ChatEmpty({ onStart }: ChatLogProps): JSX.Element {
  return (
    <EmptyState icon={IconChat} title={t("talk to the board")} action={<div class="bd-chat-starts">
      {STARTS.map((start) => <Chip key={start} onClick={() => onStart(tw(start).replace(/…$/, ""))}>{tw(start)}</Chip>)}
    </div>}>
      {t("The board's model reads what is on it and adds, relates, groups and edits things. Each change it makes is one undo.")}
    </EmptyState>
  );
}

// What went wrong with the last request.
function ChatProblem({ chat }: ChatLogProps): JSX.Element | null {
  return chat.problem ? <div class="note-error" role="alert">{errorText(chat.problem)}</div> : null;
}

type ModelSaidProps = { message: ChatMessage; words: RowWords; props: ChatLogProps };

// The model's turn: its calls (or, waiting, the proposal to tick), its words, and how it ended.
function ModelSaid({ message, words, props }: ModelSaidProps): JSX.Element {
  const isWaiting = message.proposal?.state === "waiting";
  return (
    <>
      {!isWaiting && !!message.calls?.length && <CallRows calls={message.calls} words={words} onHover={props.onHover} />}
      {message.text && <AgentMessage><Markdown text={message.text} /></AgentMessage>}
      <WebSources message={message} />
      {isWaiting ? <Proposal chat={props.chat} message={message} words={words} onHover={props.onHover} /> : <TurnFoot message={message} words={words} chat={props.chat} />}
    </>
  );
}

type CallRowsProps = { calls: ReadonlyArray<ChatCall>; words: RowWords; onHover: (id: string | null) => void; runningAt?: number };

function CallRows({ calls, words, onHover, runningAt = -1 }: CallRowsProps): JSX.Element {
  return (
    <AgentCalls>
      {calls.map((call, at) => {
        const status = at === runningAt ? "running" : callEnd(call);
        return (
          <AgentCallRow key={call.id + at} status={status} isReading={isReading(call, words)} text={callText(call, words)}
            hint={status !== "done" && status !== "running" && call.error ? errorText(call.error) : null} detail={detailOf(call, words)} ring={ringOf(call)} onRing={onHover} />
        );
      })}
    </AgentCalls>
  );
}

type TurnRunningProps = { asked: Asked; isKept: boolean; job: TrackedJob | null; words: RowWords; onHover: (id: string | null) => void };

// Whether the chat read already ends with the line asked (it was read while the turn runs: the
// board was left and opened again), so it is not drawn twice.
function isKept(asked: Asked, messages: ReadonlyArray<ChatMessage>): boolean {
  const last = messages[messages.length - 1];
  return last?.role === "you" && last.text === asked.text;
}

// The line asked and the calls made so far, the last one running.
function TurnRunning({ asked, isKept: isDrawn, job, words, onHover }: TurnRunningProps): JSX.Element {
  const calls = (job?.items ?? []).flatMap((item) => (item.call ? [item.call] : []));
  const runningAt = (job?.items ?? []).findIndex((item) => item.status === "running");
  return (
    <>
      {!isDrawn && <AgentMessage isYou>{asked.text}</AgentMessage>}
      {calls.length > 0 && <CallRows calls={calls} words={words} onHover={onHover} runningAt={runningAt} />}
      <AgentMessage isHint>{job?.cancelling ? t("stopping after this change…") : t("working…")}</AgentMessage>
    </>
  );
}

// Which model answered, when it is not the one the chat asks now (the settings' model is not named).
function whoSaid(message: ChatMessage, chat: BoardChatState): string {
  if (message.role !== "model" || valueOfModel(message.model) === valueOfModel(chat.chat?.model)) return "";
  return message.model ? t("answered by {model}", { model: message.model.id }) : t("answered by the settings' model");
}

// How a turn ended, when it says more than its words: stopped, at its limit, failed, or its
// proposal applied or discarded; and that its calls were written, by a model that cannot call tools.
function TurnFoot({ message, words, chat }: { message: ChatMessage; words: RowWords; chat: BoardChatState }): JSX.Element | null {
  const changes = (message.calls ?? []).filter((call) => call.status === "done" && !isReading(call, words)).length;
  const proposal = message.proposal;
  // A discarded proposal an apply had sent part of (it failed partway) says what was applied.
  const sentSome = proposal?.state === "applied" || (proposal?.state === "discarded" && (proposal.applied?.length ?? 0) > 0);
  const said = sentSome ? t("applied {n} of {all} changes", { n: proposal.applied?.length ?? 0, all: (proposal.applied?.length ?? 0) + (proposal.skipped?.length ?? 0) })
    : proposal?.state === "discarded" ? t("discarded · nothing changed")
    : message.stopped ? tn(changes, "stopped · {n} change kept", "stopped · {n} changes kept")
    : message.limited ? t("stopped at the turn's limit of calls")
    : "";
  const notes = [said, message.web ? t("searched the web, so its changes were proposed") : "", message.written ? t("this model cannot call tools; it wrote its calls instead") : "", whoSaid(message, chat)].filter(Boolean);
  return (
    <>
      {notes.map((note) => <div key={note} class="bd-chat-turn-foot"><span class="hint grow">{note}</span></div>)}
      {message.error && <div class="note-error" role="alert">{errorText(message.error)}</div>}
    </>
  );
}

type ProposalProps = { chat: BoardChatState; message: ChatMessage; words: RowWords; onHover: (id: string | null) => void };

// 4B: the proposal, a ticked row per change; apply sends the ticked ones, each its own undo.
function Proposal({ chat, message, words, onHover }: ProposalProps): JSX.Element {
  const changes = message.proposal?.changes ?? [];
  const kept = changes.filter((change) => !chat.off.has(change.call)).length;
  return (
    <>
      <AgentCalls label={t("the changes proposed")}>
        {changes.map((change) => <ProposedRow key={change.call} change={change} call={callOf(message, change.call)} isBusy={chat.isBusy}
          textOf={(id) => callText(callOf(message, id), words)} isOff={chat.off.has(change.call)} onFlip={() => chat.flip(change.call)} onHover={onHover} />)}
      </AgentCalls>
      <div class="bd-chat-turn-foot"><span class="hint grow">{t("{kept} of {all} changes · each lands as its own undo", { kept, all: changes.length })}</span>
        <button type="button" class="btn text small" disabled={chat.isBusy} onClick={chat.discard}>{t("discard")}</button>
        <button type="button" class="btn filled small" disabled={!kept || chat.isBusy} aria-busy={chat.isBusy} onClick={chat.apply}>{tn(kept, "apply {n} change", "apply {n} changes")}</button></div>
    </>
  );
}

// The call a change came from, by its id.
const callOf = (message: ChatMessage, id: string): ChatCall =>
  (message.calls ?? []).find((call) => call.id === id) ?? { id, tool: "", args: {}, status: "done" };

type ProposedRowProps = {
  change: ChatChange;
  call: ChatCall;
  textOf: (id: string) => string;
  isOff: boolean;
  isBusy: boolean;
  onFlip: () => void;
  onHover: (id: string | null) => void;
};

// One change: ticked to land, with the changes it needs named (unticking those unticks it).
function ProposedRow({ change, call, textOf, isOff, isBusy, onFlip, onHover }: ProposedRowProps): JSX.Element {
  const what = textOf(call.id);
  const needs = change.needs.length > 0 ? t("needs {changes}", { changes: change.needs.map(textOf).join(", ") }) : null;
  return (
    <AgentCallRow className={isOff ? "off" : ""} ring={ringOf(call)} onRing={onHover}
      lead={<Check checked={!isOff} ariaLabel={what} onChange={onFlip} disabled={isBusy}
        label={<AgentCallWhat text={what} hint={isOff ? t("left out") : null} detail={needs} />} />} />
  );
}

type ChatComposeProps = ChatPanelProps & { isRunning: boolean; isOpening: boolean; onStop: () => void };

// The sheet just opened: its line takes the focus, without scrolling the page under it.
function useFocusOnOpen(isOpening: boolean) {
  const boxRef = useRef<HTMLTextAreaElement | null>(null);
  useEffect(() => { if (isOpening) boxRef.current?.focus({ preventScroll: true }); }, [isOpening]);
  return boxRef;
}

// What the model reads besides the board, the line, and send (or stop, while it works).
function ChatCompose(props: ChatComposeProps): JSX.Element {
  const { chat, selection, isRunning, isOpening, onStop } = props;
  const boxRef = useFocusOnOpen(isOpening);
  const clean = chat.line.trim();
  // While a proposal waits, its apply is the drawer's one filled button and send steps down.
  const isWaiting = chat.changes.length > 0;
  const send = () => {
    if (!clean || chat.isBusy) return;
    chat.send(clean, [...selection], chat.isWeb);
    chat.setLine("");
  };
  return (
    <div class="bd-chat-compose stack gap-8">
      <ChatReads {...props} />
      <AgentCompose label={t("ask the board")} value={chat.line} maxLength={MAX_TEXT} disabled={isRunning} inputRef={boxRef}
        placeholder={t("ask the board, or tell it what to add…")} onLine={chat.setLine} onSend={send} />
      <div class="bd-chat-compose-foot">
        <ChatModelChip chosen={chat.chat?.model ?? null} disabled={chat.isBusy} onChoose={chat.setModel} />
        <WebChip on={chat.isWeb} disabled={isRunning} onChange={chat.setWeb} />
        <span class="hint grow">{composeHint(chat.isAskFirst, chat.isWeb)}</span>
        {isRunning
          ? <button type="button" class="btn tonal" onClick={onStop}><IconStop size="sm" />{t("stop after this change")}</button>
          : <button type="button" class={"btn " + (isWaiting ? "tonal" : "filled")} disabled={!clean || chat.isBusy} onClick={send}>{t("send")}</button>}
      </div>
    </div>
  );
}

// What the compose row says under the line: how it sends, or that its changes wait for you.
function composeHint(isAskFirst: boolean, isWeb: boolean): string {
  if (isWeb) return t("searches the web: nothing changes until you apply");
  return isAskFirst ? t("ask first: nothing changes until you apply") : t("enter sends · shift+enter a new line");
}

// A chip's icon for what it names: a picture's thumbnail, else the kind's own icon, as in the list.
function ChipIcon({ item }: { item: BoardItem }): JSX.Element {
  if (item.kind === "picture") return <img class="bd-reads-thumb" src={pictureUrl(item, 40)} alt="" />;
  const Icon = kindFor(item).icon(item);
  return <Icon size="sm" />;
}

// The things selected on the board, which the model reads as "this": a chip each, and none.
function ChatReads({ doc, selection, onSelection, isRunning }: ChatComposeProps): JSX.Element {
  const owners = doc.items.filter((it) => selection.has(it.id));
  const summary = readsSummary(scopeOf(doc.items, selection).things, useCast());
  const drop = (id: string) => onSelection(toggled(selection, id, false));
  return (
    <div class="bd-reads">
      <div class="bd-reads-head">
        <span class="cap grow">{owners.length ? t("the model also reads {things}", { things: summary || tn(owners.length, "{n} thing", "{n} things") })
          : t("the model reads the whole board; select things on it to point at them")}</span>
        {owners.length > 0 && <button type="button" class="btn text small" disabled={isRunning} onClick={() => onSelection(new Set())}>{t("none")}</button>}
      </div>
      {owners.length > 0 && <div class="bd-reads-chips" role="list" aria-label={t("what the model reads")}>
        {owners.map((it) => <Chip key={it.id} label={chipName(it)} removeLabel={t("leave {name} out", { name: chipName(it) })}
          onRemove={isRunning ? undefined : () => drop(it.id)}><ChipIcon item={it} /><span class="bd-reads-name">{chipName(it)}</span></Chip>)}
      </div>}
    </div>
  );
}
