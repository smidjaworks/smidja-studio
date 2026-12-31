// The two contexts the progress provider (state/progress.tsx) fills, and their shapes: `track`
// for whatever starts a job, and the jobs with their controls for whatever shows them (the
// stages' panels, the title bar's pill). Apart, so the pill (jobs_pill.tsx) and the provider
// read the same ones without importing each other.

import { createContext } from "../vendor/preact.module.js";
import type { RenderLine, RenderResult, TrackedJob } from "./progress_model.js";

// What a tracked job may be told: which stage shows it in full, which generate tab it belongs to
// (so another tab's same stage neither shows it nor waits on it), a sentence when the finished
// job has something to flag, its id at once (so a caller can stop it before it starts), or the
// id the server opened it under (a refine loop's step).
export type TrackOptions<T> = {
  stage?: string | null;
  tab?: string | null;
  id?: string;
  onId?: (id: string) => void;
  // The caller says the job itself, so no working toast does.
  isSaid?: boolean;
  outcome?: (result: T) => string | null | undefined;
};
// A render goes into the project's line instead of being run here: `{kind, body}` is what
// POST /renders takes, `host` the saved ComfyUI it is asked of (none: where its pipeline runs), and
// `onStart()` hears when its turn comes.
export type RenderTrackOptions<T> = TrackOptions<T> & { render: { kind: string; body: unknown; host?: string | null }; onStart?: () => void };

// `track(label, run, opts)`: runs `run(progressId)` with the progress bar following it. With
// `opts.render` there is no `run`: the job goes on the line, and answers what the render made.
export type Track =
  & (<T>(label: string, run: (progressId: string) => T | Promise<T>, opts?: TrackOptions<T>) => Promise<T>)
  & (<T = RenderResult>(label: string, run: null, opts: RenderTrackOptions<T>) => Promise<T>);

// The render line's controls.
export type RenderControls = {
  setProject: (key: string | null) => void;
  pause: () => Promise<void>;
  resume: () => Promise<void>;
  abort: (id: string) => Promise<void>;
  stopAll: (now?: boolean) => Promise<void>;
  clear: () => Promise<void>;
  // Reads the line now, after something was put on it by a route of its own (a recording).
  look: () => void;
  prompt: (id: string, promptIndex: number, action: string) => Promise<void>;
};

export type JobState = {
  jobs: TrackedJob[];
  line: RenderLine | null;
  cancel: (id?: string | null) => void;
  show: (stage: string) => () => void;
  dismiss: (id: string) => void;
  setViewer: (view: (stage: string) => void) => void;
  isLive: (id: string) => boolean;
  renders: RenderControls;
  // The stage on screen, if one shows its own job panel.
  shown: string | null;
  view: ((stage: string) => void) | null;
};

// Without a provider, tracking is just running: the run is called with no progress id.
// One body cannot spell both of Track's overloads; this is the first, and a render has no run.
const runUntracked = ((_label: string, run: (progressId?: string) => unknown) => run(undefined)) as unknown as Track;

export const ProgressContext = createContext<Track>(runUntracked);

const resolved = async (): Promise<void> => {};
export const JobContext = createContext<JobState>({
  jobs: [], line: null, cancel() {}, show: () => () => {}, dismiss() {}, setViewer() {}, isLive: () => false,
  shown: null, view: null,
  renders: {
    pause: resolved, resume: resolved, abort: resolved, stopAll: resolved, prompt: resolved, clear: resolved, look() {}, setProject() {},
  },
});
