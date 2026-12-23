// The small pieces every job panel draws (jobpanel.tsx, job_render.tsx, job_result.tsx): the
// row of segments, the spinner, and the prompt a clip prompt was written from.

import type { JSX } from "preact";
import { IconSpinner } from "../ui/icons.js";
import type { JobPrompt } from "./job_model.js";
import { t } from "../lib/i18n.js";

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
