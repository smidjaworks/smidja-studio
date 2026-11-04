// A refine loop on its prompt row (RefineOnRow): the steps while a round runs, and, when one ends
// with the panel shut, its proposal (or why it stopped) until it is looked at. And what the model
// saw in a round's images (Seen), the table the refine panel shows each round with.

import type { JSX } from "preact";
import { isBusy } from "../../state/refine.js";
import { plural } from "../../lib/format.js";
import { diffWords } from "../../lib/diff.js";
import { QUEUED, STEPS, STEP_TEXT, mergeSeen, progressOf, stepIndex, verdictOf, whereSaid } from "./refine_model.js";
import type { RefineJob, RefineRound, RefineSession, SeenRow } from "./refine_model.js";

type KeepProps = { keep: ReadonlyArray<string>; onKeep: (line: string) => void };

function KeepButton({ line, keep, onKeep }: KeepProps & { line: string }): JSX.Element {
  const isKept = keep.includes(line);
  return <button type="button" class={"btn text small" + (isKept ? " on" : "")} aria-pressed={isKept}
    title="tell the writer this is right" onClick={() => onKeep(line)}>{isKept ? "kept" : "keep"}</button>;
}

type SeenGroupProps = KeepProps & { row: SeenRow; round: RefineRound; total: number };

// One label: its line (once, where the images agree), where it was said, the verdict, and keep;
// where they disagree, a line under it for each image.
function SeenGroup({ row, round, total, keep, onKeep }: SeenGroupProps): JSX.Element {
  const verdict = verdictOf(round.lines, row.label);
  const first = row.said[0].text;
  return <div class="rf-group" role="rowgroup">
    <div class="rf-line" role="row">
      <span class="rf-key">{row.label}</span>
      <span class="rf-text">{row.agree ? first : <span class="hint">each image says something else</span>}</span>
      {total > 1 && <span class={"rf-where" + (row.agree && row.everywhere ? "" : " part")}>{whereSaid(row, total)}</span>}
      <span class={"rf-verdict " + (verdict || "none")}>{verdict || "no verdict"}</span>
      {row.agree ? <KeepButton line={`${row.label}: ${first}`} keep={keep} onKeep={onKeep} /> : <span></span>}
    </div>
    {!row.agree && row.said.map((said) => <div class="rf-line rf-sub" role="row" key={said.at}>
      <span class="rf-key">image {said.at + 1}</span><span class="rf-text">{said.text}</span>
      {total > 1 && <span></span>}<span></span>
      <KeepButton line={`${row.label}: ${said.text}`} keep={keep} onKeep={onKeep} />
    </div>)}
  </div>;
}

export function Seen({ round, keep, onKeep }: KeepProps & { round: RefineRound }): JSX.Element {
  const total = round.seen.length;
  return <div class={"rf-seen" + (total === 1 ? " one" : "")} role="table" aria-label="what the model saw">
    <div class="rf-line rf-th" role="row">
      <span role="columnheader">line</span><span role="columnheader">what the model saw</span>
      {total > 1 && <span role="columnheader">in images</span>}<span role="columnheader">verdict</span><span></span>
    </div>
    {mergeSeen(round.seen).map((row) => <SeenGroup key={row.label} row={row} round={round} total={total} keep={keep} onKeep={onKeep} />)}
  </div>;
}

// A proposal's words, those added and dropped marked.
export function DiffWords({ from, to }: { from: string; to: string }): JSX.Element {
  return <>{diffWords(from, to).map((part, i) => <span key={i} class={"rf-w " + part.kind}>{part.text} </span>)}</>;
}

type OnRowHandlers = {
  onOpen: () => void;
  onStop: () => void;
  onUse: (text: string) => void;
  onDismiss: () => void;
  onResume: () => void;
  onDiscard: () => void;
};

// A round running: the steps, what the step is doing, stop and open.
function RowRunning({ loop, job, onStop, onOpen }: { loop: RefineSession; job: RefineJob | null } & Pick<OnRowHandlers, "onStop" | "onOpen">): JSX.Element {
  const at = stepIndex(loop.step);
  const doing = (job && job.queued) || loop.phase === QUEUED ? QUEUED : (job && job.phase) || STEP_TEXT[loop.step] + "…";
  return <div class="rf-onrow" role="status" aria-label="refining">
    <span class="rf-chip live"><span class="rf-dot"></span>refining · round {loop.rounds.length + 1}{loop.auto ? ` · auto-run, ${loop.auto} left` : ""}</span>
    <div class="rf-onrow-bar">
      <span class="rf-mini" aria-hidden="true">{STEPS.map(([id], k) => <span key={id} class={k < at ? "done" : k === at ? "now" : ""}></span>)}</span>
      <span class="hint grow">{doing}{progressOf(job)}</span>
      <button type="button" class="btn text small" disabled={loop.stopped} onClick={onStop}>{loop.stopped ? "stopping…" : "stop"}</button>
      <button type="button" class="btn tonal small" onClick={onOpen}>open</button>
    </div>
  </div>;
}

// The server stopped part-way through a round; what it had rendered and described is kept.
function RowInterrupted({ loop, onResume, onDiscard }: { loop: RefineSession } & Pick<OnRowHandlers, "onResume" | "onDiscard">): JSX.Element {
  const at = (loop.pending && loop.pending.at) || "render";
  const ids = loop.pending && loop.pending.ids;
  return <div class="rf-onrow" role="status" aria-label="refine interrupted">
    <div class="rf-onrow-bar warn">
      <span class="grow">Round {loop.rounds.length + 1} was cut off at <b>{STEP_TEXT[at] || at}</b> when the server stopped{
        ids ? `; its ${ids.length} render${ids.length === 1 ? " is" : "s are"} kept` : ""}.</span>
      <button type="button" class="btn text small" onClick={onDiscard}>discard</button>
      <button type="button" class="btn filled small" onClick={onResume}>resume</button>
    </div>
  </div>;
}

// A round that ended with the panel shut: its proposal to use, or that there was nothing to change.
function RowEnded({ loop, onDismiss, onOpen, onUse }: { loop: RefineSession } & Pick<OnRowHandlers, "onDismiss" | "onOpen" | "onUse">): JSX.Element {
  const last = loop.rounds[loop.rounds.length - 1] || null;
  const isReady = !!(last && last.proposal && !last.unchanged);
  return <div class="rf-onrow" role="status" aria-label={isReady ? "refine proposal" : "refine finished"}>
    <span class="rf-chip ok"><span class="rf-dot"></span>{isReady ? "proposal ready" : "nothing to change"} · {plural(loop.rounds.length, "round")}</span>
    {isReady && last && <div class="rf-onrow-bar">
      <span class="hint">proposed</span>
      <span class="grow rf-onrow-text"><DiffWords from={last.prompt} to={last.proposal} /></span>
      <button type="button" class="btn text small" onClick={onDismiss}>dismiss</button>
      <button type="button" class="btn tonal small" onClick={onOpen}>review</button>
      <button type="button" class="btn filled small" onClick={() => onUse(last.proposal)}>use this</button>
    </div>}
    {!isReady && <button type="button" class="btn text small" onClick={onDismiss}>dismiss</button>}
  </div>;
}

type RefineOnRowProps = OnRowHandlers & { loop: RefineSession; job: RefineJob | null };

// How a refine loop is getting on, shown on its prompt row: the steps while a round runs, and,
// when one ends with the panel shut, its proposal (or why it stopped) until it is looked at.
export function RefineOnRow({ loop, job, onOpen, onStop, onUse, onDismiss, onResume, onDiscard }: RefineOnRowProps): JSX.Element | null {
  if (isBusy(loop)) return <RowRunning loop={loop} job={job} onStop={onStop} onOpen={onOpen} />;
  if (loop.step === "interrupted") return <RowInterrupted loop={loop} onResume={onResume} onDiscard={onDiscard} />;
  if (!loop.unseen) return null;
  if (loop.step === "failed" && loop.failure) {
    return <div class="rf-onrow" role="status" aria-label="refine stopped">
      <div class="rf-onrow-bar warn">
        <span class="grow">Refine stopped at <b>{loop.failure.step}</b>: {loop.failure.message}</span>
        <button type="button" class="btn text small" onClick={onDismiss}>dismiss</button>
        <button type="button" class="btn tonal small" onClick={onOpen}>open</button>
      </div>
    </div>;
  }
  return <RowEnded loop={loop} onDismiss={onDismiss} onOpen={onOpen} onUse={onUse} />;
}
