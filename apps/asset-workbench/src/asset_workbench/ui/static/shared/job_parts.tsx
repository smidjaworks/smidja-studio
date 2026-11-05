// The small pieces every job panel draws (jobpanel.tsx, job_render.tsx, job_result.tsx): the
// thin progress bar, the row of segments, the spinner, and the prompt a clip prompt was written from.

import type { JSX } from "preact";
import { IconSpinner } from "../ui/icons.js";
import { percentOf } from "../lib/format.js";
import type { JobPrompt } from "./job_model.js";
import { t } from "../lib/i18n.js";

type ProgressBarProps = { job: { label: string; done?: number | null; total?: number | null } };

// How far a job has got, as a thin bar: filled to `done` of `total`, or sliding while the
// total is not known.
export function ProgressBar({ job }: ProgressBarProps): JSX.Element {
  const isKnown = job.total != null && job.total > 0;
  const percent = percentOf(job.done ?? 0, job.total ?? 0);
  return <div class="progress-bar" role="progressbar" aria-label={job.label}
      aria-valuemin={0} aria-valuemax={100} aria-valuenow={isKnown ? percent : undefined}>
    <span class={isKnown ? "" : "indeterminate"} style={isKnown ? `width: ${percent}%` : undefined}></span>
  </div>;
}

// Under a clip prompt written from a picture, the prompt it was written from (its base).
export function WrittenFrom({ prompt }: { prompt: JobPrompt | null | undefined }): JSX.Element | null {
  const base = prompt && prompt.source && prompt.source.prompt;
  return base ? <div class="rtext-base" title={base}>{t("written from")} · <span aria-label={t("written from")}>{base}</span></div> : null;
}

type SegmentsProps = { states: ReadonlyArray<string>; label: string; now: number; max: number };

export function Segments({ states, label, now, max }: SegmentsProps): JSX.Element {
  return <div class="segs" role="progressbar" aria-label={label}
      aria-valuemin={0} aria-valuemax={max} aria-valuenow={now}
      style={`grid-template-columns: repeat(${Math.max(states.length, 1)}, minmax(0, 1fr))`}>
    {states.map((state, i) => <span class={"seg " + state} key={i}></span>)}
  </div>;
}

export function Spinner(): JSX.Element {
  return <IconSpinner className="jspin" stroke={3} />;
}
