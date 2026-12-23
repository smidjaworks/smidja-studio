// The stage-level view of a running job: what is happening, per prompt and per
// image, rather than one number. PromptsJob shows the model's reply filling in;
// RenderJob (job_render.tsx) shows every image of a render, RenderResult (job_result.tsx)
// what it left behind, and WaitingRenders the renders behind it. All read the job
// state state/progress.tsx polls; what they say is job_model.ts's.

import type { JSX } from "preact";
import { clock } from "../state/progress.js";
import { IconButton } from "../ui/icon_button.js";
import { IconX } from "../ui/icons.js";
import { pad } from "../lib/format.js";
import { t, tn, tw, tx, w, errorText } from "../lib/i18n.js";
import { LOST, waitingLabel } from "./job_model.js";
import type { WaitingJob } from "./job_model.js";
import { Segments, Spinner } from "./job_parts.js";

export { ProgressBar } from "./job_parts.js";
export { RenderJob } from "./job_render.js";
export { RenderResult } from "./job_result.js";

// ---- prompts ---------------------------------------------------------------

const PHASES = [
  ["connecting", w("Connecting")],
  ["waiting", w("Waiting for the model")],
  ["writing", w("Writing")],
  ["parsing", w("Parsing")],
] as const;

// One prompt the model is writing, as the job holds it.
type WrittenPrompt = { status: string; label?: string; prompt?: string; axes?: string[] };
type PromptsJobState = {
  label: string; items: WrittenPrompt[]; elapsed_ms: number; total?: number | null; phase?: string | null;
  stalled?: boolean; cancelling?: boolean;
};

// Connecting, waiting, writing, parsing: the ones passed, the one it is on.
function Phases({ phase }: { phase?: string | null }): JSX.Element {
  const at = Math.max(0, PHASES.findIndex(([id]) => id === phase));
  return <div class="phases">
    {PHASES.map(([id, text], index) => <span key={id}
      class={"phase " + (index < at ? "done" : index === at && phase ? "live" : "wait")}>
      <span class="pdot"></span>{tw(text)}</span>)}
  </div>;
}

// One prompt's row: what the model has written of it, or a skeleton while it has not started.
function WrittenRow({ row, index }: { row: WrittenPrompt | null; index: number }): JSX.Element {
  if (!row) return <div class="prow waiting">
    <div class="pidx">{pad(index + 1)}</div>
    <div class="pbody"><span class="skel short"></span><span class="skel"></span></div>
    <span></span>
  </div>;
  const isWriting = row.status === "writing";
  return <div class={"prow " + (isWriting ? "writing" : "")}>
    <div class="pidx">{pad(index + 1)}</div>
    <div class="pbody">
      <div class="phead"><span class="plabel">{row.label || "…"}</span>
        {isWriting && <span class="writing-tag">{t("writing…")}</span>}</div>
      <div class="ptext">{row.prompt}{isWriting && <span class="caret"></span>}</div>
      {row.axes?.length ? <div class="paxes">{row.axes.map((axis) => <span class="chip">{axis}</span>)}</div> : ""}
    </div>
    <span></span>
  </div>;
}

type PromptsJobProps = { job: PromptsJobState; count: number; onStop: () => void };

export function PromptsJob({ job, count, onStop }: PromptsJobProps): JSX.Element {
  const total = job.total || count;
  const doneCount = job.items.filter((item) => item.status === "done").length;
  const writing = job.items.find((item) => item.status === "writing");
  const segments = Array.from({ length: total }, (_, index) =>
    index < doneCount ? "ok" : index === doneCount && writing ? "run" : "wait");
  const rows = Array.from({ length: Math.max(total, job.items.length) }, (_, index) => job.items[index] || null);
  return <><div class="job">
    <div class="job-head">
      <Spinner />
      <span class="job-title">{job.stalled ? LOST : job.cancelling ? t("Stopping…") : t("Writing prompts")}</span>
      <span class="grow"></span>
      <span class="mono">{clock(job.elapsed_ms)}</span>
      <button type="button" class="btn tonal" disabled={job.cancelling} onClick={onStop}>{t("stop")}</button>
    </div>
    <Phases phase={job.phase} />
    <div class="job-line">
      <Segments states={segments} label={t("prompts received")} now={doneCount} max={total} />
      <span class="job-count">{tx("{n} / {count} prompts", { n: <b>{doneCount}</b>, count: total })}</span>
    </div>
    <p class="hint">{t("Prompts appear as the model writes them.")}</p>
  </div>
  <div class="plist jlist">
    {rows.map((row, index) => <WrittenRow key={index} row={row} index={index} />)}
  </div></>;
}

type PromptsOutcomeProps = {
  incomplete: { reason: string; error?: unknown }; received: number; wanted: number; onKeep: () => void; onRetry: () => void;
};

// What a finished or interrupted prompt run says, for the banner above the rows.
export function PromptsOutcome({ incomplete, received, wanted, onKeep, onRetry }: PromptsOutcomeProps): JSX.Element {
  const isStopped = incomplete.reason === "stopped";
  return <div class={"job " + (isStopped ? "" : "err")}>
    <div class="job-head">
      <span class="job-title">{isStopped
        ? t("Stopped after {n} of {count} prompts", { n: received, count: wanted })
        : t("Stopped after {n} of {count} prompts: the model's reply was cut off", { n: received, count: wanted })}</span>
    </div>
    {!!incomplete.error && <div class="job-error">{errorText(incomplete.error)}</div>}
    <p class="hint">{t("The {n} it already wrote are kept below.", { n: received })}</p>
    <div class="job-actions">
      <button type="button" class="btn filled" onClick={onRetry}>{t("start over")}</button>
      <button type="button" class="btn tonal" onClick={onKeep}>{t("keep these {n}", { n: received })}</button>
    </div>
  </div>;
}

// ---- waiting ---------------------------------------------------------------

type WaitingRendersProps = { queued: WaitingJob[]; onCancel: (id: string) => void };

// The renders waiting behind the running one, each with its way off the line. One a restart cut
// off says so: it goes first once the line is resumed (the held note over the steps).
export function WaitingRenders({ queued, onCancel }: WaitingRendersProps): JSX.Element | null {
  if (!queued.length) return null;
  return <div class="job waiting-list">
    <div class="job-head">
      <span class="wl-title">{t("Waiting")}</span>
      <span class="hint">{tn(queued.length, "{n} render · each starts when the one before ends", "{n} renders · each starts when the one before ends")}</span>
      <span class="grow"></span>
      <button type="button" class="btn tonal small" onClick={() => queued.forEach((waiting) => onCancel(waiting.id))}>{t("cancel all waiting")}</button>
    </div>
    <ol class="wlist">
      {queued.map((waiting, index) => <li class="wrow" key={waiting.id}>
        <span class="mono">{index + 1}</span>
        <span class="wlabel one-line">{waitingLabel(waiting)}</span>
        <span class="hint">{waiting.entry?.state === "interrupted" ? t("cut off by a restart")
          : waiting.entry && waiting.entry.asked_at ? t("asked {time}", { time: waiting.entry.asked_at.slice(11, 16) }) : ""}</span>
        <IconButton icon={IconX} size="sm" label={t("take render {n} off the line", { n: index + 1 })}
          disabled={waiting.cancelling} onClick={() => onCancel(waiting.id)} />
      </li>)}
    </ol>
  </div>;
}
