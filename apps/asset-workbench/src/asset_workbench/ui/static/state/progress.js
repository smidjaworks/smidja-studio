"use strict";

// What the things that take a while are doing: writing prompts (one streamed LLM
// reply) and rendering (many ComfyUI generations). The provider at the root holds
// the one running job. A tracked request carries an id the server files its state
// under -- phase, one item per prompt or image, the sampler step -- and the
// provider polls that until the request settles.
//
// The stage that started a job shows it in full (see shared/jobpanel.js). Everywhere
// else a compact strip says it is still going, and a job that ended with
// something to know about (a failed image, a dropped connection) stays on the
// strip until it is looked at or dismissed, instead of vanishing.

import { createContext } from "../vendor/preact.module.js";
import { useCallback, useContext, useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";

const POLL_MS = 250;
const STALL_AFTER = 8; // consecutive failed polls, about two seconds
// A request that has had no answer to its polls for this long (two minutes) is given up on, so
// one hung request cannot hold the render line for ever; stopping a stalled job does it sooner.
const GIVE_UP_AFTER = 480;
// A counted job with no items (measuring frames) that has not moved for this long
// is called slow. Rendering is left out: one image can legitimately take longer.
const SLOW_AFTER_MS = 20000;

// Without a provider, tracking is just running.
const ProgressContext = createContext((label, run) => run(undefined));
const JobContext = createContext({ jobs: [], cancel() {}, show() {}, dismiss() {}, setViewer() {}, isLive: () => false });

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
  // Every job running or kept, oldest first. They are independent: writing prompts
  // while a render runs must not take the render's panel, poll or result away.
  const [jobs, setJobs] = useState([]);
  const live = useRef(new Set()); // ids still being followed; a dismissed one drops out
  const lanes = useRef({}); // exclusive key -> { tail, count } of the jobs in line
  const waiting = useRef(new Map()); // id of a queued job -> how to take it off the line
  const givingUp = useRef(new Map()); // id of a running job -> how to stop waiting for its request
  const visible = useRef(null); // the stage on screen that renders its own job panel
  const viewer = useRef(null); // how the strip's "view" gets back to a stage
  const [, tick] = useState(0);

  const change = useCallback((id, fn) =>
    setJobs((all) => all.map((j) => (j.id === id ? fn(j) : j))), []);

  // opts.stage: which stage shows this job in full. opts.outcome(result): a
  // sentence when the finished job has something to flag, else nothing.
  // opts.exclusive: a key; jobs sharing it run one at a time, in the order they
  // were asked for, and one asked for while another runs waits as "queued". Its
  // `run` is not called until its turn, so whatever it reads is read then.
  // opts.again: {kind, body}, the request again as plain data. A job that has to wait is
  // filed in the project with it, so a reload does not lose it (see state/waiting.js);
  // the file entry goes when the job starts or is cancelled.
  // opts.onId(id): told the job's id at once, so a caller can stop it before its `run` is called.
  // opts.id: follow a job the server opened under an id of its own (a refine loop's step).
  const track = useCallback((label, run, opts = {}) => {
    const id = opts.id || newId();
    live.current.add(id);
    if (opts.onId) opts.onId(id);
    const lane = opts.exclusive
      ? (lanes.current[opts.exclusive] ||= { tail: Promise.resolve(), count: 0 })
      : null;
    const queued = !!lane && lane.count > 0;
    const kept = queued && !!opts.again;
    if (kept) {
      api.generate.keepWaiting({ id, kind: opts.again.kind, body: opts.again.body, label }).catch(() => {});
    }
    const unkeep = () => { if (kept) api.generate.dropWaiting(id).catch(() => {}); };
    setJobs((all) => [...all, {
      id, label, stage: opts.stage || null, running: true, queued, cancelling: false,
      phase: null, done: 0, total: null, items: [], elapsed_ms: 0, problem: null,
    }]);

    let timer = null;
    let misses = 0;
    const flag = (stalled) =>
      change(id, (j) => (j.stalled !== stalled ? { ...j, stalled } : j));
    const poll = () => {
      timer = setInterval(() => {
        api
          .progress(id)
          .then((data) => {
            misses = 0;
            if (!live.current.has(id) || !data.label) return;
            change(id, (j) => ({ ...j, phase: data.phase, done: data.done, total: data.total,
              items: data.items, elapsed_ms: data.elapsed_ms, stalled: false }));
          })
          // One dropped poll is noise; a run of them means the server is gone and
          // the bar is frozen, which the title should say rather than imply progress.
          .catch(() => {
            if (++misses >= STALL_AFTER) flag(true);
            if (misses >= GIVE_UP_AFTER && givingUp.current.has(id)) givingUp.current.get(id)();
          });
      }, POLL_MS);
    };

    const forget = () => {
      live.current.delete(id);
      setJobs((all) => all.filter((j) => j.id !== id));
    };
    const settle = (result) => {
      clearInterval(timer);
      if (!live.current.has(id)) return;
      const problem = opts.outcome ? opts.outcome(result) : null;
      // If its stage is on screen the stage shows the outcome; the strip is for
      // someone who has gone elsewhere.
      if (problem && visible.current !== opts.stage) {
        // Kept, so a failure doesn't disappear with the bar. The stage clears it
        // once it is on screen (useJob), the strip's dismiss clears it anywhere.
        change(id, (j) => ({ ...j, running: false, problem }));
      } else {
        forget();
      }
    };

    // Starts the request; the returned promise is the request's own.
    const start = () => {
      unkeep();
      change(id, (j) => (j.queued ? { ...j, queued: false } : j));
      poll();
      let promise;
      try {
        // Raced with a way out: a request that never answers would otherwise keep its place in
        // the line for ever. The request itself is left to finish or fail on its own.
        const gone = new Promise((_, reject) => {
          givingUp.current.set(id, () => reject(new Error("the server stopped answering, so the wait for it was given up")));
        });
        promise = Promise.race([Promise.resolve(run(id)), gone]);
      } catch (error) {
        settle();
        throw error;
      }
      promise.then(settle, () => settle()).then(() => givingUp.current.delete(id));
      return promise;
    };

    if (!lane) return start();

    const prev = lane.tail;
    lane.count += 1;
    let cancelled = false;
    const result = new Promise((resolve, reject) => {
      // A queued job taken off the line before its turn never calls `run`.
      waiting.current.set(id, () => {
        cancelled = true;
        waiting.current.delete(id);
        unkeep();
        forget();
        reject(Object.assign(new Error("cancelled"), { cancelled: true }));
      });
      prev.then(() => {
        if (cancelled) return;
        waiting.current.delete(id);
        try { start().then(resolve, reject); } catch (error) { reject(error); }
      });
    });
    // The next job waits for this one's turn to be over, and for everything before it.
    lane.tail = Promise.all([prev, result.then(() => {}, () => {})]).then(() => { lane.count -= 1; });
    return result;
  }, []);

  const latest = useRef([]);
  latest.current = jobs;
  // The job a control belongs to; with no id, the newest one running (not waiting).
  const cancel = useCallback((id) => {
    const all = latest.current;
    const current = id
      ? all.find((j) => j.id === id)
      : [...all].reverse().find((j) => j.running && !j.queued);
    if (!current || !current.running) return;
    if (current.queued) {
      const drop = waiting.current.get(current.id);
      if (drop) drop();
      return;
    }
    // With the server not answering there is nothing to ask it to stop: stop waiting instead.
    if (current.stalled && givingUp.current.has(current.id)) {
      givingUp.current.get(current.id)();
      return;
    }
    api.cancelJob(current.id).catch(() => {});
    change(current.id, (j) => ({ ...j, cancelling: true }));
  }, []);

  const dismiss = useCallback((id) => {
    live.current.delete(id);
    setJobs((all) => all.filter((j) => j.id !== id));
  }, []);

  // A stage that draws its own panel says so, and the strip steps aside.
  const show = useCallback((stage) => {
    // A panel inside a stage (the refine panel on the prompts stage) claims the slot while it is open
    // and hands it back to the stage under it when it closes, instead of leaving it empty.
    const under = visible.current;
    visible.current = stage;
    tick((n) => n + 1);
    // A finished job this stage was keeping a problem for is looked at now.
    const seen = latest.current.filter((j) => !j.running && j.stage === stage).map((j) => j.id);
    for (const id of seen) live.current.delete(id);
    if (seen.length) setJobs((all) => all.filter((j) => !seen.includes(j.id)));
    return () => {
      if (visible.current === stage) visible.current = under;
      tick((n) => n + 1);
    };
  }, []);

  const setViewer = useCallback((fn) => { viewer.current = fn; }, []);
  // Whether this page is still following a job: how a render filed in the project is told from
  // one this page is itself holding in line.
  const isLive = useCallback((id) => live.current.has(id), []);
  const strips = jobs.filter((j) => j.stage !== visible.current);

  return html`<${ProgressContext.Provider} value=${track}>
    <${JobContext.Provider} value=${{ jobs, cancel, show, dismiss, setViewer, isLive }}>
      ${children}
      ${strips.length > 0 && html`<div class="jstrips">
        ${strips.map((j) => html`<${Strip} key=${j.id} job=${j}
          onView=${j.stage && viewer.current ? () => viewer.current(j.stage) : null}
          onCancel=${() => cancel(j.id)}
          onDismiss=${() => dismiss(j.id)} />`)}
      </div>`}
    <//>
  <//>`;
}

// What the strip says about a job, kept apart from the markup so it can be checked
// without a running job. idleMs is how long the count has stood still.
export function stripDetail(job, idleMs) {
  const known = job.total != null && job.total > 0;
  const counted = job.running && known && job.items.length === 0;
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
      : `${job.done.toLocaleString("en-US")} / ${job.total.toLocaleString("en-US")}`;
    // Only a rate worth trusting: a few seconds in, and some progress made.
    if (counted && job.done > 0 && job.elapsed_ms >= 3000) {
      const left = (job.elapsed_ms * (job.total - job.done)) / job.done;
      detail += ` · ${percent}% · about ${clock(left)} left`;
    }
    if (slow) detail += ` · nothing new for ${Math.round(idleMs / 1000)} s`;
  }
  return { detail, slow, percent, known };
}

function Strip({ job, onView, onCancel, onDismiss }) {
  const moved = useRef({ done: job.done, at: Date.now() });
  if (moved.current.done !== job.done) moved.current = { done: job.done, at: Date.now() };
  const { detail, slow, percent, known } = stripDetail(job, Date.now() - moved.current.at);
  return html`<div class=${"jstrip" + (job.problem ? " bad" : slow ? " slow" : "")} role="status">
    <div class="jstrip-bar" role="progressbar" aria-label=${job.label}
        aria-valuemin="0" aria-valuemax="100" aria-valuenow=${known ? percent : null}>
      <span class=${"jstrip-fill" + (known || !job.running ? "" : " indeterminate")}
            style=${known || !job.running ? `width: ${job.running ? percent : 100}%` : null}></span>
    </div>
    <div class="jstrip-row">
      <span class="jdot"></span>
      <span class="jstrip-title">${job.problem || job.label}</span>
      <span class="jstrip-detail">${job.queued ? "queued, waiting for the one before" : detail}</span>
      <span class="grow"></span>
      ${job.running && !job.queued && html`<span class="mono">${clock(job.elapsed_ms)}</span>`}
      ${job.queued && html`<button class="btn tonal small" onClick=${onCancel}>cancel</button>`}
      ${onView && html`<button class="btn text small" onClick=${onView}>view</button>`}
      ${!job.running && html`<button class="btn tonal small" onClick=${onDismiss}>dismiss</button>`}
    </div>
  </div>`;
}

export function useProgress() {
  return useContext(ProgressContext);
}

// The newest job this stage started, plus the controls. Calling it also tells
// the provider this stage is on screen, so the strip steps aside.
export function useJob(stage) {
  const { jobs, cancel, show, dismiss, setViewer } = useContext(JobContext);
  useEffect(() => show(stage), [stage]);
  // Jobs waiting their turn are listed apart: the stage's panel is for the one
  // that is actually going.
  const mine = jobs.filter((j) => j.stage === stage);
  const job = [...mine].reverse().find((j) => !j.queued) || null;
  const queued = mine.filter((j) => j.queued);
  // With no id, this stage's own newest job (a waiting one counts). The provider's no-id fallback is
  // the newest running job of any stage, which is never what a stage's stop button means.
  const stop = (id) => {
    const own = typeof id === "string" ? id : (job || queued[queued.length - 1] || {}).id;
    if (own) cancel(own);
  };
  return { job, queued, cancel: stop, dismiss, setViewer };
}

// The newest running job whichever stage started it, for the activity rail's live card.
export function useLiveJob() {
  const { jobs, cancel } = useContext(JobContext);
  const job = [...jobs].reverse().find((j) => j.running && !j.queued) || null;
  return { job, cancel: () => cancel(job && job.id) };
}

// Every job and how to stop one, for something outside the stages that follows its own jobs
// by id (the refine loops, which carry on with their panel closed).
export function useJobs() {
  const { jobs, cancel } = useContext(JobContext);
  return { jobs, cancel };
}

export function useIsLive() {
  return useContext(JobContext).isLive;
}

export function useViewer(fn) {
  const { setViewer } = useContext(JobContext);
  useEffect(() => { setViewer(fn); });
}
