// What the things that take a while are doing: writing prompts (one streamed LLM
// reply) and rendering (many ComfyUI generations). The provider at the root holds
// the jobs. A tracked request carries an id the server files its state under --
// phase, one item per prompt or image, the sampler step -- and the provider polls
// that until the request settles.
//
// A render is not a request the page holds open: it goes into the open project's
// render line on the server (POST /renders), which runs one at a time and keeps going
// through a reload, a dropped connection or a restart. The provider follows the line
// (GET /renders) for every render job, the page's own and ones it finds there (asked for
// by another tab, by a refine loop, or before a reload), and holds the line's controls:
// pause, resume, stop after this image, stop now, and hold, release or stop one prompt.
//
// The stage that started a job shows it in full (see shared/jobpanel.tsx). Everywhere
// else a pill in the title bar says it is still going (JobsPill, jobs_pill.tsx), and its
// list holds a compact strip per job; a job that ended with something to know about (a failed
// image, a dropped connection) stays there, the pill red, until it is looked at or
// dismissed, instead of vanishing. Nothing is drawn over the page.
//
// This module is the provider and the hooks the page reads it by; its parts are progress_*.ts:
// the job's shape and words (_model), the state (_store), the line (_line), track (_track),
// the controls (_controls) and the two contexts (_context).

import { useCallback, useContext, useEffect, useRef } from "../vendor/hooks.module.js";
import type { JSX } from "preact";
import { JobContext, ProgressContext } from "./progress_context.js";
import type { JobState, RenderControls, Track } from "./progress_context.js";
import { useJobStore, useLineStore } from "./progress_store.js";
import { lineApplier, useLineLook, useSetProject } from "./progress_line.js";
import { useTrack } from "./progress_track.js";
import { useCancel, useRenderControls, useShownStage } from "./progress_controls.js";
import type { RenderLine, TrackedJob } from "./progress_model.js";

export { clock, jobLine, stripDetail } from "./progress_model.js";
export type { JobItem, RenderLine, RenderResult, TrackedJob } from "./progress_model.js";
export type { RenderControls, Track, TrackOptions } from "./progress_context.js";
export { JobsPill } from "./jobs_pill.js";

// Every job, the line, and how to follow and stop them.
function useJobState(): { track: Track; state: JobState } {
  const store = useJobStore();
  const lineStore = useLineStore();
  const givingUp = useRef(new Map<string, () => void>());
  const applyLine = lineApplier(store, lineStore);
  useLineLook(store, lineStore, applyLine);
  const setProject = useSetProject(store, lineStore);
  const track = useTrack(store, lineStore, givingUp);
  const { adopt, ...renders } = useRenderControls(store, lineStore, applyLine, setProject);
  const cancel = useCancel(store, givingUp, adopt);
  const dismiss = useCallback((id: string) => store.forget(id), []);
  const { show, setViewer, view } = useShownStage(store);
  // Whether this page is still following a job, by id.
  const isLive = useCallback((id: string) => store.live.current.has(id), []);
  const { jobs } = store;
  // A render waiting its turn is listed by the stage's own panel, not as a strip each.
  const strips = jobs.filter((job) => job.stage !== store.visible.current && !(job.render && job.queued && job.running));
  const waiting = jobs.filter((job) => job.render && job.queued && job.running).length;
  return {
    track,
    state: { jobs, line: lineStore.line, cancel, show, dismiss, setViewer, isLive, renders, strips, waiting, view },
  };
}

type ProgressProviderProps = { children: Children };

export function ProgressProvider({ children }: ProgressProviderProps): JSX.Element {
  const { track, state } = useJobState();
  return (
    <ProgressContext.Provider value={track}>
      <JobContext.Provider value={state}>
        {children}
      </JobContext.Provider>
    </ProgressContext.Provider>
  );
}

// `track(label, run, opts)`: runs `run(progressId)` with the progress bar following it. With
// `opts.render` (the render line's `{kind, body}`) there is no `run`: the job goes on the line.
export function useProgress(): Track {
  return useContext(ProgressContext);
}

type UseJobOptions = { tab?: string | null };

// The newest job this stage started, plus the controls. Calling it also tells
// the provider this stage is on screen, so the strip steps aside. With opts.tab, only
// the jobs started in that generate tab count.
export function useJob(stage: string, opts: UseJobOptions = {}) {
  const { jobs, line, cancel, show, dismiss, setViewer, renders } = useContext(JobContext);
  useEffect(() => show(stage), [stage]);
  // Jobs waiting their turn are listed apart: the stage's panel is for the one
  // that is actually going.
  const mine = jobs.filter((job) => job.stage === stage && (opts.tab == null || job.tab === opts.tab));
  const job = [...mine].reverse().find((one) => !one.queued) || null;
  const queued = mine.filter((one) => one.queued && one.running).sort((a, b) => (a.place || 0) - (b.place || 0));
  // With no id, this stage's own newest job (a waiting one counts). The provider's no-id fallback is
  // the newest running job of any stage, which is never what a stage's stop button means.
  const stop = (id?: unknown) => {
    const own = typeof id === "string" ? id : (job || queued[queued.length - 1])?.id;
    if (own) cancel(own);
  };
  return { job, queued, cancel: stop, dismiss, setViewer, line, renders };
}

// The newest running job whichever stage started it, for what follows a job ending (the review count).
export function useLiveJob(): { job: TrackedJob | null; cancel: () => void } {
  const { jobs, cancel } = useContext(JobContext);
  const job = [...jobs].reverse().find((one) => one.running && !one.queued) || null;
  return { job, cancel: () => cancel(job && job.id) };
}

// Every job and how to stop one, for something outside the stages that follows its own jobs
// by id (the refine loops, which carry on with their panel closed).
export function useJobs(): Pick<JobState, "jobs" | "cancel"> {
  const { jobs, cancel } = useContext(JobContext);
  return { jobs, cancel };
}

export function useViewer(view: (stage: string) => void): void {
  const { setViewer } = useContext(JobContext);
  useEffect(() => { setViewer(view); });
}

// The open project's render line, for the app: it says which project is open (`key`, null
// for none), and gets the line back, with what to do about renders a restart left in it.
export function useRenderLine(key: string | null): { line: RenderLine | null } & Pick<RenderControls, "resume" | "clear"> {
  const { line, renders } = useContext(JobContext);
  useEffect(() => { renders.setProject(key); }, [key]);
  return { line, resume: renders.resume, clear: renders.clear };
}
