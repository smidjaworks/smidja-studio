"use strict";

// What the things that take a while are doing: writing prompts (one streamed LLM
// reply) and rendering (many ComfyUI generations). The provider at the root holds
// the one running job. A tracked request carries an id the server files its state
// under -- phase, one item per prompt or image, the sampler step -- and the
// provider polls that until the request settles.
//
// The stage that started a job shows it in full (see jobpanel.js). Everywhere
// else a compact strip says it is still going, and a job that ended with
// something to know about (a failed image, a dropped connection) stays on the
// strip until it is looked at or dismissed, instead of vanishing.

import { createContext } from "./vendor/preact.module.js";
import { useCallback, useContext, useEffect, useRef, useState } from "./vendor/hooks.module.js";
import { html } from "./html.js";
import * as api from "./api.js";

const POLL_MS = 250;
const STALL_AFTER = 8; // consecutive failed polls, about two seconds
// A counted job with no items (measuring frames) that has not moved for this long
// is called slow. Rendering is left out: one image can legitimately take longer.
const SLOW_AFTER_MS = 20000;

// Without a provider, tracking is just running.
const ProgressContext = createContext((label, run) => run(undefined));
const JobContext = createContext({ job: null, cancel() {}, show() {}, dismiss() {}, setViewer() {} });

function newId() {
  return typeof crypto.randomUUID === "function"
    ? crypto.randomUUID()
    : Date.now().toString(36) + Math.random().toString(36).slice(2);
}

export function clock(ms) {
  const s = Math.max(0, Math.round((ms || 0) / 1000));
  return String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0");
}

export function ProgressProvider({ children }) {
  const [job, setJob] = useState(null);
  const shown = useRef(null);
  const visible = useRef(null); // the stage on screen that renders its own job panel
  const viewer = useRef(null); // how the strip's "view" gets back to a stage
  const [, tick] = useState(0);

  // opts.stage: which stage shows this job in full. opts.outcome(result): a
  // sentence when the finished job has something to flag, else nothing.
  const track = useCallback((label, run, opts = {}) => {
    const id = newId();
    shown.current = id;
    setJob({
      id, label, stage: opts.stage || null, running: true, cancelling: false,
      phase: null, done: 0, total: null, items: [], elapsed_ms: 0, problem: null,
    });

    let misses = 0;
    const flag = (stalled) =>
      setJob((current) => (current && current.id === id && current.stalled !== stalled
        ? { ...current, stalled } : current));
    const timer = setInterval(() => {
      api
        .progress(id)
        .then((data) => {
          misses = 0;
          if (shown.current !== id || !data.label) return;
          setJob((current) =>
            current && current.id === id
              ? { ...current, phase: data.phase, done: data.done, total: data.total,
                  items: data.items, elapsed_ms: data.elapsed_ms, stalled: false }
              : current
          );
        })
        // One dropped poll is noise; a run of them means the server is gone and
        // the bar is frozen, which the title should say rather than imply progress.
        .catch(() => { if (++misses >= STALL_AFTER) flag(true); });
    }, POLL_MS);

    const settle = (result) => {
      clearInterval(timer);
      if (shown.current !== id) return;
      const problem = opts.outcome ? opts.outcome(result) : null;
      // If its stage is on screen the stage shows the outcome; the strip is for
      // someone who has gone elsewhere.
      if (problem && visible.current !== opts.stage) {
        // Kept, so a failure doesn't disappear with the bar. The stage clears it
        // once it is on screen (useJob), the strip's dismiss clears it anywhere.
        setJob((current) => (current && current.id === id ? { ...current, running: false, problem } : current));
      } else {
        shown.current = null;
        setJob(null);
      }
    };

    let promise;
    try {
      promise = Promise.resolve(run(id));
    } catch (error) {
      settle();
      throw error;
    }
    promise.then(settle, () => settle());
    return promise;
  }, []);

  const latest = useRef(null);
  latest.current = job;
  const cancel = useCallback(() => {
    const current = latest.current;
    if (!current || !current.running) return;
    api.cancelJob(current.id).catch(() => {});
    setJob((now) => (now && now.id === current.id ? { ...now, cancelling: true } : now));
  }, []);

  const dismiss = useCallback(() => {
    shown.current = null;
    setJob(null);
  }, []);

  // A stage that draws its own panel says so, and the strip steps aside.
  const show = useCallback((stage) => {
    visible.current = stage;
    tick((n) => n + 1);
    setJob((current) => (current && !current.running && current.stage === stage ? null : current));
    return () => {
      if (visible.current === stage) visible.current = null;
      tick((n) => n + 1);
    };
  }, []);

  const setViewer = useCallback((fn) => { viewer.current = fn; }, []);
  const view = job && job.stage && viewer.current ? () => viewer.current(job.stage) : null;
  const strip = job && job.stage !== visible.current;

  return html`<${ProgressContext.Provider} value=${track}>
    <${JobContext.Provider} value=${{ job, cancel, show, dismiss, setViewer }}>
      ${children}
      ${strip && html`<${Strip} job=${job} onView=${view} onDismiss=${dismiss} />`}
    <//>
  <//>`;
}

function Strip({ job, onView, onDismiss }) {
  const known = job.total != null && job.total > 0;
  const moved = useRef({ done: job.done, at: Date.now() });
  if (moved.current.done !== job.done) moved.current = { done: job.done, at: Date.now() };
  const counted = job.running && known && job.items.length === 0;
  const idleMs = Date.now() - moved.current.at;
  const slow = counted && !job.stalled && idleMs >= SLOW_AFTER_MS;
  const percent = known ? Math.min(100, Math.round((100 * job.done) / job.total)) : 0;
  const failed = job.items.filter((i) => i.status === "failed").length;
  const running = job.items.find((i) => i.status === "running");
  let detail = "";
  if (job.running && known) {
    detail = job.items.some((i) => "image_index" in i)
      ? `image ${Math.min(job.done + 1, job.total)} / ${job.total}` +
        (running && running.steps ? ` · step ${running.step} / ${running.steps}` : "") +
        (failed ? ` · ${failed} failed` : "")
      : `${job.done.toLocaleString()} / ${job.total.toLocaleString()}`;
    // Only a rate worth trusting: a few seconds in, and some progress made.
    if (counted && job.done > 0 && job.elapsed_ms >= 3000) {
      const left = (job.elapsed_ms * (job.total - job.done)) / job.done;
      detail += ` · ${percent}% · about ${clock(left)} left`;
    }
    if (slow) detail += ` · nothing new for ${Math.round(idleMs / 1000)} s`;
  }
  return html`<div class=${"jstrip" + (job.problem ? " bad" : slow ? " slow" : "")} role="status">
    <div class="jstrip-bar" role="progressbar" aria-label=${job.label}
        aria-valuemin="0" aria-valuemax="100" aria-valuenow=${known ? percent : null}>
      <span class=${"jstrip-fill" + (known || !job.running ? "" : " indeterminate")}
            style=${known || !job.running ? `width: ${job.running ? percent : 100}%` : null}></span>
    </div>
    <div class="jstrip-row">
      <span class="jdot"></span>
      <span class="jstrip-title">${job.problem || job.label}</span>
      <span class="jstrip-detail">${detail}</span>
      <span class="grow"></span>
      ${job.running && html`<span class="mono">${clock(job.elapsed_ms)}</span>`}
      ${onView && html`<button class="btn text small" onClick=${onView}>view</button>`}
      ${!job.running && html`<button class="btn tonal small" onClick=${onDismiss}>dismiss</button>`}
    </div>
  </div>`;
}

export function useProgress() {
  return useContext(ProgressContext);
}

// The running job if this stage started it, plus the controls. Calling it also
// tells the provider this stage is on screen, so the strip steps aside.
export function useJob(stage) {
  const { job, cancel, show, dismiss, setViewer } = useContext(JobContext);
  useEffect(() => show(stage), [stage]);
  return { job: job && job.stage === stage ? job : null, cancel, dismiss, setViewer };
}

// The running job whichever stage started it, for the activity rail's live card.
export function useLiveJob() {
  const { job, cancel } = useContext(JobContext);
  return { job: job && job.running ? job : null, cancel };
}

export function useViewer(fn) {
  const { setViewer } = useContext(JobContext);
  useEffect(() => { setViewer(fn); });
}
