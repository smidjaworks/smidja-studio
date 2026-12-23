// Review of one run (TODO canvas 2026-11-16, RA): what one job of the render line made, reviewed
// on its own. A job's renders can sit in several run folders (a retry makes a folder per image),
// so the run is the job: its address is #/assets?review=1&job=<id>, several jobs (a dialog's
// renders, a generate run and its retries) with commas, and the server answers their own renders
// (`job:` in the assets' search, catalog/library_query.py). The jobs page's finished render cards
// and generate's "this run" open it; the review stage names the run and drops the filter by its
// chip.

import { useContext, useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { JobContext } from "../state/progress_context.js";
import { allSessions, wordsOf } from "../state/dialog_sessions.js";

// The address's key for the jobs under review.
export const JOB_PARAM = "job";

// The jobs an address names ("rq-1,rq-2"), none when it names none.
export const jobsIn = (param: string | null | undefined): string[] =>
  (param || "").split(",").map((one) => one.trim()).filter(Boolean);

// The search term that keeps what the jobs made.
export const jobTerm = (jobs: ReadonlyArray<string>): string => (jobs.length ? "job:" + jobs.join(",") : "");

// The assets' address that opens the review of the jobs' renders.
export const reviewOf = (jobs: ReadonlyArray<string>): Record<string, string> =>
  ({ state: "to_review", review: "1", [JOB_PARAM]: jobs.join(",") });

// What a run is called in its review: the dialog that asked for it, else its job's own label.
export function useRunTitle(jobs: ReadonlyArray<string>): string | null {
  const { jobs: tracked, line } = useContext(JobContext);
  const isMine = (id: string | null | undefined): boolean => !!id && jobs.includes(id);
  const session = allSessions().find((one) => Object.values(one.runs).some((run) => isMine(run.id)));
  const words = session && wordsOf(session);
  if (session && words) return words.title(session);
  const entry = line?.entries.find((one) => isMine(one.id));
  return entry?.label || tracked.find((job) => isMine(job.id))?.label || null;
}

const keyOf = (jobs: ReadonlyArray<string>): string => jobs.join(",");

// How many of each run's renders still wait for review, by its jobs; read again when `tick`
// changes (something was kept or dropped). A run not read yet waits for none.
export function useWaiting(runs: ReadonlyArray<ReadonlyArray<string>>, tick: unknown): (jobs: ReadonlyArray<string>) => number {
  const keys = [...new Set(runs.filter((jobs) => jobs.length > 0).map(keyOf))].sort();
  const asked = keys.join(" ");
  const [counts, setCounts] = useState<Record<string, number>>({});
  useEffect(() => {
    let isLive = true;
    const read = (key: string) => api.assets.search("state:review " + jobTerm(key.split(",")), { limit: 1 })
      .then((answer) => [key, answer.total] as const, () => [key, 0] as const);
    Promise.all(keys.map(read)).then((pairs) => { if (isLive) setCounts(Object.fromEntries(pairs)); });
    return () => { isLive = false; };
  }, [asked, tick]);
  return (jobs) => counts[keyOf(jobs)] ?? 0;
}
