// What a model did, drawn one way wherever a turn is shown (code review 2026-11-10, FE-X1): the
// board's chat, the recipes planner and the log dock's sessions. A call is a row: its mark (a tick,
// an eye for a read, a spinner while it runs, a cross when refused, a warning when the tool
// failed), its words, and under them an id or why it was refused or failed. Pointing at a row, or moving the focus onto it, rings the thing it
// touched. A line said is a message, the person's on the right. The line sent to a model is one
// compose box, whose Enter sends and shift+Enter starts a new line.

import type { ComponentChildren, JSX } from "preact";
import { classes } from "../lib/format.js";
import { TextArea } from "../ui/fields.js";
import { IconCheck, IconEye, IconSpinner, IconWarn, IconX } from "../ui/icons.js";

// How a kept call ended: made, refused (not made) or failed (the tool broke making it, not a
// refusal). A row kept before `failed` said refused with the code agent.tool_failed.
export type CallEnd = "done" | "refused" | "failed";
type KeptCall = { status?: string; error?: { code?: string } | null };

export function callEnd(call: KeptCall): CallEnd {
  if (call.status === "failed" || (call.status === "refused" && call.error?.code === "agent.tool_failed")) return "failed";
  return call.status === "refused" ? "refused" : "done";
}

type AgentCallsProps = { label?: string; numbered?: boolean; children: ComponentChildren };

// The rows of one turn, in the order they were made.
export function AgentCalls({ label, numbered = false, children }: AgentCallsProps): JSX.Element {
  return numbered
    ? <ol class="agent-calls" aria-label={label}>{children}</ol>
    : <ul class="agent-calls" aria-label={label}>{children}</ul>;
}

type AgentCallWhatProps = { text: ComponentChildren; detail?: string | null; hint?: string | null; children?: ComponentChildren };

// A call's words, and under them why it was refused (or what else to know), else its id; then
// anything more the place shows of it (the sessions' arguments).
export function AgentCallWhat({ text, detail, hint, children }: AgentCallWhatProps): JSX.Element {
  return (
    <span class="agent-call-what"><span>{text}</span>
      {hint ? <span class="hint">{hint}</span> : detail && <span class="agent-call-id">{detail}</span>}{children}</span>
  );
}

function markOf(status: string, isReading: boolean): JSX.Element {
  if (status === "running") return <IconSpinner size="sm" />;
  if (status === "refused") return <IconX size="sm" />;
  if (status === "failed") return <IconWarn size="sm" />;
  return isReading ? <IconEye size="sm" /> : <IconCheck size="sm" />;
}

type AgentCallRowProps = Partial<AgentCallWhatProps> & {
  status?: string;
  isReading?: boolean;
  // In place of the mark and the words: a control that holds them (a proposed change's tick).
  lead?: ComponentChildren;
  // The thing the call touched, ringed while the row is pointed at or focused.
  ring?: string | null;
  onRing?: (id: string | null) => void;
  className?: string;
};

export function AgentCallRow({ status = "", isReading = false, lead, text, detail, hint, ring = null, onRing, className = "", children }: AgentCallRowProps): JSX.Element {
  const rings = onRing ? {
    onPointerEnter: () => onRing(ring), onPointerLeave: () => onRing(null),
    onFocusIn: () => onRing(ring), onFocusOut: () => onRing(null),
  } : {};
  // A row with nothing to press is reached by Tab only when it has a thing to ring.
  const tabIndex = onRing && ring && lead == null ? 0 : undefined;
  return (
    <li class={classes("agent-call", status, className)} tabIndex={tabIndex} {...rings}>
      {lead ?? <><span class="agent-call-mark">{markOf(status, isReading)}</span><AgentCallWhat text={text} detail={detail} hint={hint}>{children}</AgentCallWhat></>}
    </li>
  );
}

type AgentMessageProps = { isYou?: boolean; isHint?: boolean; children: ComponentChildren };

// A line in the exchange: the person's (on the right), as typed, or the model's, whose words are
// markdown (`<AgentMessage><Markdown text={…} /></AgentMessage>`).
export function AgentMessage({ isYou = false, isHint = false, children }: AgentMessageProps): JSX.Element {
  return <div class={"agent-msg" + (isYou ? " you" : "") + (isHint ? " hint" : "")}>{children}</div>;
}

type AgentComposeProps = {
  label: string;
  value: string;
  placeholder: string;
  onLine: (line: string) => void;
  onSend: () => void;
  rows?: number;
  disabled?: boolean;
  maxLength?: number;
  inputRef?: { current: HTMLTextAreaElement | null };
};

// The line to send a model: Enter sends, shift+Enter is a new line.
export function AgentCompose({ label, value, placeholder, onLine, onSend, rows = 2, disabled, maxLength, inputRef }: AgentComposeProps): JSX.Element {
  return (
    <TextArea bare className="agent-compose-box" rows={rows} label={label} value={value} placeholder={placeholder} disabled={disabled}
      maxLength={maxLength} inputRef={inputRef} sendsOnEnter onSubmit={onSend} onInput={(event) => onLine(event.currentTarget.value)} />
  );
}
