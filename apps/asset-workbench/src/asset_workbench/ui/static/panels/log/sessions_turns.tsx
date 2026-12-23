// A session's turns (sessions.tsx): unfolded under its row, a line each; and in a dialog, each
// turn's figures, its calls and the run's transcript as PydanticAI keeps it.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogFoot } from "../../ui/dialog_foot.js";
import { CouldNotLoad } from "../../ui/empty.js";
import { Facts } from "../../ui/facts.js";
import type { Fact } from "../../ui/facts.js";
import { costText, countText, cutText, msText, timeText, whenText } from "../../lib/format.js";
import { callDetail, callSays } from "../../lib/agent_tools.js";
import type { AgentTools, ToolCall } from "../../lib/agent_tools.js";
import { errorText, t, tw, w } from "../../lib/i18n.js";
import { AgentCallRow, AgentCalls, callEnd } from "../../shared/agent_log.js";
import type { CallEnd } from "../../shared/agent_log.js";
import { useSession } from "./sessions_state.js";
import type { AgentSession, AgentTurn } from "./sessions_state.js";
import type { SessionActions } from "./sessions.js";

// How a turn ended, as its chip says it (a marked word) and the chip's colour.
const ENDED: Record<AgentTurn["ended"], [string, string]> = {
  done: [w("done"), "ok"],
  stopped: [w("stopped"), "warn"],
  limited: [w("call limit"), "warn"],
  failed: [w("failed"), "danger"],
  refused: [w("refused"), "danger"],
};

// A call as the chat keeps it: the tool, its arguments, done, refused or failed (with why).
type CallRow = ToolCall & { status?: string; error?: Schema<"Error"> };

const NO_NAMES = new Map<string, string>();
const callsOf = (turn: AgentTurn): CallRow[] => turn.calls as unknown as CallRow[];
const endedAs = (end: CallEnd) => (call: CallRow): boolean => callEnd(call) === end;

// The calls that ended `end`, as one line: how many, and the first one's reason.
function unmadeLine(calls: CallRow[], end: "refused" | "failed"): string {
  const first = calls[0]?.error;
  const why = first ? errorText(first) : "";
  return end === "refused" ? t("{n} refused: {why}", { n: calls.length, why }) : t("{n} failed: {why}", { n: calls.length, why });
}

// What the turn did: its calls, said as the chat says them, and the first refusal's and fault's reason.
function DidLine({ turn, tools }: { turn: AgentTurn; tools: AgentTools }): JSX.Element {
  const calls = callsOf(turn);
  const done = calls.filter(endedAs("done")).map((call) => callSays(tools, call, NO_NAMES));
  const unmade = (["refused", "failed"] as const).map((end) => [end, calls.filter(endedAs(end))] as const).filter(([, rows]) => rows.length > 0);
  const said = unmade.map(([end, rows]) => unmadeLine(rows, end));
  return (
    <span class="did">
      {done.length ? done.join(", ") : !said.length && t("no call")}
      {said.length > 0 && <span class="ag-refused">{(done.length ? ", " : "") + said.join(", ")}</span>}
      {turn.text && <span class="ag-reply"> · “{cutText(turn.text, 140)}”</span>}
    </span>
  );
}

type TurnLineProps = { turn: AgentTurn; tools: AgentTools; onTrail: (requestId: string) => void };

// One turn: when (finding its lines in the trail), what was said and done, how long, how it ended.
function TurnLine({ turn, tools, onTrail }: TurnLineProps): JSX.Element {
  const requestId = turn.request_id;
  const said = turn.line || callsOf(turn).map((call) => callSays(tools, call, NO_NAMES)).join(", ");
  const [ended, tone] = ENDED[turn.ended] ?? ENDED.done;
  return (
    <div class="ag-turn">
      {requestId
        ? <button type="button" class="btn text small ag-at" title={t("its lines in the trail")} onClick={() => onTrail(requestId)}>{timeText(turn.at)}</button>
        : <span class="ag-at">{timeText(turn.at)}</span>}
      <span><span class="said">{said}</span>{turn.line && <><br /><DidLine turn={turn} tools={tools} /></>}</span>
      <span class="mono">{msText(turn.ms)}{turn.tokens_in > 0 && " · " + t("{n} in", { n: countText(turn.tokens_in) })}</span>
      <span class={"chip " + tone}>{tw(ended)}</span>
    </div>
  );
}

// Why the session's turns could not be read, and reading them again.
function SessionUnread({ failed, onRetry }: { failed: string | null; onRetry: () => void }): JSX.Element | null {
  return failed ? <CouldNotLoad inline title={t("the session could not be read")} onRetry={onRetry}>{failed}</CouldNotLoad> : null;
}

type SessionTurnsProps = { session: AgentSession; actions: SessionActions };

// A session unfolded under its row: a line per turn, then what can be done with it.
export function SessionTurns({ session, actions }: SessionTurnsProps): JSX.Element {
  const { turns, failed, reload } = useSession(session.id);
  const isHere = session.kind === "chat" && !!session.board && session.project === actions.project;
  return (
    <div class="ag-detail">
      <SessionUnread failed={failed} onRetry={reload} />
      {turns?.map((turn) => <TurnLine key={turn.id} turn={turn} tools={actions.tools} onTrail={actions.onTrail} />)}
      <div class="ag-actions">
        <button type="button" class="btn tonal small" onClick={() => actions.onTurns(session)}>{t("each turn's calls and transcript…")}</button>
        {isHere && <button type="button" class="btn text small" onClick={() => actions.onOpenBoard(session.board)}>{t("open the board →")}</button>}
        <span class="grow"></span>
        <button type="button" class="btn text small" onClick={() => actions.onRemove(session)}>{t("remove…")}</button>
      </div>
    </div>
  );
}

// A turn's figures, as the trail's detail lists them.
function turnFacts(turn: AgentTurn): (Fact | false | "" | null)[] {
  return [
    [t("model"), turn.model ? `${turn.model} · ${turn.provider}` : null, { mono: true }],
    [t("took"), msText(turn.ms), { mono: true }],
    [t("requests"), turn.requests, { mono: true }],
    [t("tokens"), t("{in} in · {out} out", { in: countText(turn.tokens_in), out: countText(turn.tokens_out) }), { mono: true }],
    turn.cache_in > 0 && [t("cached"), countText(turn.cache_in), { mono: true }],
    turn.searches > 0 && [t("searches"), turn.searches, { mono: true }],
    [t("cost"), turn.cost == null ? null : costText(turn.cost), { mono: true }],
    turn.request_id && [t("request"), turn.request_id, { mono: true }],
  ];
}

type CallItemProps = { call: CallRow; tools: AgentTools };

// A call as the chat draws it (shared/agent_log.tsx), with the arguments it was given under it.
function CallItem({ call, tools }: CallItemProps): JSX.Element {
  const end = callEnd(call);
  return (
    <AgentCallRow status={end} text={callSays(tools, call, NO_NAMES)}
      hint={end !== "done" && call.error ? errorText(call.error) : callDetail(tools, call) || null}>
      <code class="ag-call-args">{call.tool} {JSON.stringify(call.args)}</code>
    </AgentCallRow>
  );
}

// One turn in the dialog: its line, figures, calls, and the transcript on asking.
function TurnSection({ turn, tools }: { turn: AgentTurn; tools: AgentTools }): JSX.Element {
  const [isShown, setShown] = useState(false);
  const calls = callsOf(turn);
  return (
    <section class="ag-turn-full">
      <h4>{whenText(turn.at)} {turn.line && <span class="said">· {turn.line}</span>}</h4>
      <Facts columns="auto" items={turnFacts(turn)} />
      {calls.length > 0 && <AgentCalls numbered>{calls.map((call, at) => <CallItem key={at} call={call} tools={tools} />)}</AgentCalls>}
      {turn.text && <p class="ag-said">{turn.text}</p>}
      {turn.transcript && <button type="button" class="btn text small" aria-expanded={isShown} onClick={() => setShown(!isShown)}>
        {isShown ? t("hide the transcript") : t("the transcript")}</button>}
      {isShown && <pre class="ag-transcript">{JSON.stringify(turn.transcript, null, 2)}</pre>}
    </section>
  );
}

type TurnsDialogProps = { session: AgentSession; tools: AgentTools; onClose: () => void };

export function TurnsDialog({ session, tools, onClose }: TurnsDialogProps): JSX.Element {
  const { turns, failed, reload } = useSession(session.id);
  const title = t("{title}: each turn", { title: session.title });
  return (
    <Dialog label={title} size="tool" onClose={onClose}>
      <DialogHeader title={title} onClose={onClose} />
      <div class="dialog-body ag-turns">
        <SessionUnread failed={failed} onRetry={reload} />
        {turns?.map((turn) => <TurnSection key={turn.id} turn={turn} tools={tools} />)}
      </div>
      <DialogFoot onCancel={onClose} cancelLabel={t("close")} />
    </Dialog>
  );
}
