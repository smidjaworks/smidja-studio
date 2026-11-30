// The jobs page's right column (page.tsx): the strip picked on the left, in full. A render running
// on the line is the render generate shows (shared/job_render.tsx, `RenderJob`: its images, its
// prompts and the line's controls) with *open in generate →* in its head; anything else is its
// strip again, larger, with its own buttons, and a render's *open in generate →* under it.

import type { JSX } from "preact";
import { useContext, useEffect, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import { RenderJob } from "../../shared/jobpanel.js";
import type { Job, JobPrompt } from "../../shared/job_model.js";
import { JobContext } from "../../state/progress_context.js";
import type { RenderEntry, TrackedJob } from "../../state/progress_model.js";
import type { JobRow } from "./rows.js";
import { JobStrip } from "./strip.js";

// A strip as the page lists it: its row, and the line entry of an ended render.
export type PageRow = { row: JobRow; entry: RenderEntry | null };

// The open game's prompts of the active tab, read once: a render of another tab numbers its own.
function useActivePrompts(): JobPrompt[] {
  const [prompts, setPrompts] = useState<JobPrompt[]>([]);
  useEffect(() => {
    api.prompts.read().then((answer) => setPrompts(answer.prompts.filter((prompt) => prompt.prompt.trim()))).catch(() => {});
  }, []);
  return prompts;
}

// One prompt per index the render's images name, its words when it is the active tab's.
function promptsOf(job: TrackedJob, prompts: JobPrompt[]): JobPrompt[] {
  const count = Math.max(0, ...job.items.map((item) => (item.prompt_index ?? -1) + 1));
  return Array.from({ length: count }, (_, at) => prompts[at] ?? { label: t("prompt {n}", { n: at + 1 }), prompt: "" });
}

// The tab a render was asked in ("1" for one from before tabs), or null for no render.
const tabOf = ({ row, entry }: PageRow): string | null =>
  (row.job?.render ? row.job.entry?.tab ?? "1" : entry ? entry.tab ?? "1" : null);

const isRendering = (job: TrackedJob | null): job is TrackedJob =>
  !!job && !!job.render && job.running && !job.queued && job.items.length > 0;

type PickedJobProps = { picked: PageRow; activeTab: string | null; waiting: number; onOpenGenerate: (tab: string) => void };

export function PickedJob({ picked, activeTab, waiting, onOpenGenerate }: PickedJobProps): JSX.Element {
  const state = useContext(JobContext);
  const prompts = useActivePrompts();
  const tab = tabOf(picked);
  const open = tab && <button type="button" class="btn text small" onClick={() => onOpenGenerate(tab)}>{t("open in generate →")}</button>;
  const { job } = picked.row;
  if (isRendering(job)) {
    // A render's items always carry their prompt and image index; the schema leaves them open.
    return <div class="jobs-detail"><RenderJob job={job as Job} prompts={promptsOf(job, tab === activeTab ? prompts : [])} aside={open}
      onStop={() => state.cancel(job.id)} controls={state.renders} waiting={waiting} /></div>;
  }
  return (
    <div class="jobs-detail">
      <div class="jobs-detail-strip"><JobStrip row={picked.row} /></div>
      {open && <div class="jobs-detail-acts">{open}</div>}
    </div>
  );
}
