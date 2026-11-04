// The progress provider's state (state/progress.tsx): the jobs and the render line, with the
// small changes every part of it is made of. Refs hold what the provider's own callbacks read
// between draws (which jobs are still followed, the line as last read, the open project), so a
// callback made once still sees the newest.

import { useCallback, useRef, useState } from "../vendor/hooks.module.js";
import type { RenderLine, RenderResult, TrackedJob } from "./progress_model.js";

// A render waiting for its entry to end: how to settle what `track` answered.
export type PendingRender = {
  resolve: (result: unknown) => void;
  reject: (error: unknown) => void;
  outcome?: (result: RenderResult) => string | null | undefined;
  onStart?: () => void;
  started: boolean;
};

// Every job running or kept, oldest first. They are independent: writing prompts while a
// render runs must not take the render's panel, poll or result away.
export function useJobStore() {
  const [jobs, setJobs] = useState<TrackedJob[]>([]);
  const live = useRef(new Set<string>()); // ids still being followed; a dismissed one drops out
  const latest = useRef<TrackedJob[]>([]);
  latest.current = jobs;
  const visible = useRef<string | null>(null); // the stage on screen that renders its own job panel
  const change = useCallback((id: string, edit: (job: TrackedJob) => TrackedJob) =>
    setJobs((all) => all.map((job) => (job.id === id ? edit(job) : job))), []);
  const forget = useCallback((id: string) => {
    live.current.delete(id);
    setJobs((all) => all.filter((job) => job.id !== id));
  }, []);
  // A job that ended with something to say stays on the strip when its stage is not on
  // screen; otherwise it goes.
  const finish = useCallback((id: string, stage: string | null | undefined, problem: string | null | undefined) => {
    if (!live.current.has(id)) return;
    if (problem && visible.current !== stage) {
      change(id, (job) => ({ ...job, running: false, queued: false, problem }));
    } else {
      forget(id);
    }
  }, []);
  return { jobs, setJobs, live, latest, visible, change, forget, finish };
}

export type JobStore = ReturnType<typeof useJobStore>;

// The open project's render line, and the render jobs waiting for their entry to end.
export function useLineStore() {
  const [line, setLine] = useState<RenderLine | null>(null);
  const lineRef = useRef<RenderLine | null>(null);
  const project = useRef<string | null>(null);
  const pending = useRef(new Map<string, PendingRender>());
  // Renders this page has seen end, so an answer from before they ended never brings one back.
  const ended = useRef(new Set<string>());
  const wakeLine = useRef<() => void>(() => {});
  const takePending = (id: string): PendingRender | undefined => {
    const wait = pending.current.get(id);
    pending.current.delete(id);
    return wait;
  };
  return { line, setLine, lineRef, project, pending, ended, wakeLine, takePending };
}

export type LineStore = ReturnType<typeof useLineStore>;
