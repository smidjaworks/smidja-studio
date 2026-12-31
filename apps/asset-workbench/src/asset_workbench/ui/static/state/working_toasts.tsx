// A tracked job no place on screen shows is said as a working toast (the long-work canvas, A):
// picking frames from a clip in assets, keeping pictures, measuring frames, describing a board.
// The place that shows its own job in full (`useJob`, `shown`; a job tracked `isSaid`, which its
// caller says itself wherever it is), the render line (generate) and the
// jobs page (every job) say theirs themselves: while the jobs page shows, no working toast does. The toast comes once the job has run a moment, follows its count,
// has *jobs →* (its row on the jobs page) and *stop*, and goes when the job ends; what it made is
// its caller's to say.

import { useContext, useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { JobContext } from "./progress_context.js";
import { stripDetail } from "./progress_model.js";
import type { TrackedJob } from "./progress_model.js";
import { WORKING_DELAY, useBanner } from "../ui/banner.js";
import type { CloseToast, ToastOptions, Toaster } from "../ui/banner.js";
import { joined } from "../lib/format.js";
import { t } from "../lib/i18n.js";
import { JOBS_PLACE, formatRoute, hashPath } from "../lib/route.js";

// The jobs page with the job's row lit (panels/jobs/page.tsx reads `?job=`).
const showOnJobsPage = (id: string): void => {
  location.hash = `${formatRoute({ place: JOBS_PLACE })}?job=${encodeURIComponent(id)}`;
};

// Whether the job is one this watcher says: running, not a render, not stopping, and not the job of
// the place on screen.
const isUnseen = (shown: string | null) => (job: TrackedJob): boolean =>
  job.running && !job.queued && !job.render && !job.cancelling && !job.isSaid && job.stage !== shown;

// The unseen jobs that have run a moment by this page's clock (`since`: when each was first seen),
// and how long until the next one has; the server's own time is not known while its request is out.
function ripe(unseen: TrackedJob[], since: Map<string, number>): { ready: TrackedJob[]; wait: number | null } {
  const now = Date.now();
  for (const job of unseen) if (!since.has(job.id)) since.set(job.id, now);
  for (const id of [...since.keys()]) if (!unseen.some((job) => job.id === id)) since.delete(id);
  const ready = unseen.filter((job) => now - (since.get(job.id) as number) >= WORKING_DELAY); // set just above
  const left = unseen.filter((job) => !ready.includes(job)).map((job) => WORKING_DELAY - (now - (since.get(job.id) as number)));
  return { ready, wait: left.length ? Math.max(0, Math.min(...left)) : null };
}

// How a job is said in a working toast: its bar and count, the way to its row and its stop.
export function toastOfJob(job: TrackedJob, stop: (id: string) => void): ToastOptions {
  const told = stripDetail(job, 0);
  return {
    progress: told.known ? told.percent : null, detail: joined(job.phase, told.detail),
    link: { label: t("jobs →"), onClick: () => showOnJobsPage(job.id) },
    action: { label: t("stop"), onClick: () => stop(job.id) },
  };
}

const say = (showBanner: Toaster, job: TrackedJob, stop: (id: string) => void): CloseToast =>
  showBanner.working(job.label, { ...toastOfJob(job, stop), key: `job:${job.id}` });

// Whether the jobs page is the place shown, followed as the address changes.
function useOnJobsPage(): boolean {
  const isOn = (): boolean => hashPath(location.hash) === `/${JOBS_PLACE}`;
  const [isShown, setShown] = useState(isOn);
  useEffect(() => {
    const hear = (): void => setShown(isOn());
    addEventListener("hashchange", hear);
    return () => removeEventListener("hashchange", hear);
  }, []);
  return isShown;
}

export function WorkingToasts(): null {
  const { jobs: all, cancel, shown } = useContext(JobContext);
  const jobs = useOnJobsPage() ? [] : all;
  const showBanner = useBanner();
  const said = useRef(new Map<string, CloseToast>());
  const since = useRef(new Map<string, number>());
  const [tick, setTick] = useState(0);
  useEffect(() => {
    const { ready, wait } = ripe(jobs.filter(isUnseen(shown)), since.current);
    const ids = new Set(ready.map((job) => job.id));
    for (const [id, close] of said.current) {
      if (!ids.has(id)) { close(); said.current.delete(id); }
    }
    for (const job of ready) said.current.set(job.id, say(showBanner, job, cancel));
    if (wait === null) return undefined;
    const timer = setTimeout(() => setTick((n) => n + 1), wait + 10);
    return () => clearTimeout(timer);
  }, [jobs, shown, tick]);
  useEffect(() => () => { for (const close of said.current.values()) close(); }, []);
  return null;
}
