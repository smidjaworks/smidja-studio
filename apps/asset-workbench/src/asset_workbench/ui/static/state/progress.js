"use strict";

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
// else a pill in the title bar says it is still going (JobsPill), and its list holds a
// compact strip per job; a job that ended with something to know about (a failed
// image, a dropped connection) stays there, the pill red, until it is looked at or
// dismissed, instead of vanishing. Nothing is drawn over the page.

import { createContext } from "../vendor/preact.module.js";
import { useCallback, useContext, useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { IconPause, IconPlay, IconRing, IconStop } from "../ui/icons.js";
import { useKeys } from "../lib/keys.js";
import { pad, percentOf } from "../lib/format.js";
import { useBanner } from "../ui/banner.js";
import { useClickAway } from "../lib/hooks.js";

const POLL_MS = 250;
// The render line is read this often while anything in it is running or waiting, and
// slowly otherwise, to notice a render asked for elsewhere (another tab, a refine loop).
const LINE_BUSY_MS = 400;
const LINE_IDLE_MS = 3000;
const STALL_AFTER = 8; // consecutive failed polls, about two seconds
// A request that has had no answer to its polls for this long (two minutes) is given up on, so
// one hung request cannot hold its job for ever; stopping a stalled job does it sooner.
const GIVE_UP_AFTER = 480;
// A counted job with no items (measuring frames) that has not moved for this long
// is called slow. Rendering is left out: one image can legitimately take longer.
const SLOW_AFTER_MS = 20000;
const ENDED = ["done", "failed", "stopped"];

// Without a provider, tracking is just running.
const ProgressContext = createContext((label, run) => run(undefined));
const JobContext = createContext({
  jobs: [], line: null, cancel() {}, show() {}, dismiss() {}, setViewer() {}, isLive: () => false,
  strips: [], waiting: 0, view: null,
  renders: { pause() {}, resume() {}, abort() {}, stopAll() {}, prompt() {}, clear() {}, setProject() {} },
});

function newId() {
  return typeof crypto.randomUUID === "function"
    ? crypto.randomUUID()
    : Date.now().toString(36) + Math.random().toString(36).slice(2);
}

export function clock(ms) {
  const s = Math.max(0, Math.round((ms || 0) / 1000));
  return pad(Math.floor(s / 60)) + ":" + pad(s % 60);
}

// A running job's line: its phase and how long it has run, "packing · 00:12".
export function jobLine(job) {
  return [job.phase, job.elapsed_ms ? clock(job.elapsed_ms) : ""].filter(Boolean).join(" · ");
}

// What a render's entry says it made, in the shape the render routes answer with.
function answerOf(entry) {
  const r = entry.result || {};
  return {
    run_image_ids: r.run_image_ids || [],
    failed_count: r.failed || 0,
    stopped: !!r.stopped,
    aborted: r.aborted || 0,
    not_rendered: r.not_rendered || 0,
    skipped: r.skipped || [],
  };
}

const cancelled = (text) => Object.assign(new Error(text), { cancelled: true });

export function ProgressProvider({ children }) {
  // Every job running or kept, oldest first. They are independent: writing prompts
  // while a render runs must not take the render's panel, poll or result away.
  const [jobs, setJobs] = useState([]);
  const showBanner = useBanner();
  const live = useRef(new Set()); // ids still being followed; a dismissed one drops out
  const givingUp = useRef(new Map()); // id of a running job -> how to stop waiting for its request
  const visible = useRef(null); // the stage on screen that renders its own job panel
  const viewer = useRef(null); // how the strip's "view" gets back to a stage
  const [, tick] = useState(0);
  // The open project's render line, and the render jobs waiting for their entry to end:
  // id -> { resolve, reject, outcome, onStart, started }.
  const [line, setLine] = useState(null);
  const lineRef = useRef(null);
  const project = useRef(null);
  const pending = useRef(new Map());
  // Renders this page has seen end, so an answer from before they ended never brings one back.
  const ended = useRef(new Set());
  const wakeLine = useRef(() => {});

  const change = useCallback((id, fn) =>
    setJobs((all) => all.map((j) => (j.id === id ? fn(j) : j))), []);

  const latest = useRef([]);
  latest.current = jobs;

  const forget = useCallback((id) => {
    live.current.delete(id);
    setJobs((all) => all.filter((j) => j.id !== id));
  }, []);

  // A job that ended with something to say stays on the strip when its stage is not on
  // screen; otherwise it goes.
  const finish = useCallback((id, stage, problem) => {
    if (!live.current.has(id)) return;
    if (problem && visible.current !== stage) {
      change(id, (j) => ({ ...j, running: false, queued: false, problem }));
    } else {
      forget(id);
    }
  }, []);

  // ---- renders: the line on the server ---------------------------------------------

  const settleRender = (job, entry) => {
    const wait = pending.current.get(job.id);
    pending.current.delete(job.id);
    ended.current.add(job.id);
    if (entry.state === "failed") {
      const error = new Error(entry.error || "the render failed");
      finish(job.id, job.stage, `Render failed: ${entry.error || "unknown error"}`);
      if (wait) wait.reject(error);
      return;
    }
    if (entry.state === "stopped" && !entry.started_at) {
      forget(job.id);
      if (wait) wait.reject(cancelled("taken off the line"));
      return;
    }
    const answer = answerOf(entry);
    const problem = wait && wait.outcome ? wait.outcome(answer) : null;
    finish(job.id, job.stage, problem);
    if (wait) wait.resolve(answer);
  };

  const applyLine = (data, key) => {
    if (key !== project.current) return; // an answer for the project before a switch
    lineRef.current = data;
    setLine(data);
    const entries = new Map(data.entries.map((e) => [e.id, e]));
    const progress = data.progress;
    // A render this page did not ask for (another tab, a refine loop, before a reload) is
    // followed like its own; one the page already follows (a refine step) is left to it.
    const adopted = data.entries.filter((e) =>
      (e.state === "waiting" || e.state === "running") && !live.current.has(e.id) && !ended.current.has(e.id));
    for (const e of adopted) live.current.add(e.id);
    const waitingIds = data.entries.filter((e) => e.state === "waiting").map((e) => e.id);
    setJobs((all) => {
      const next = all.map((j) => {
        // A job followed by its own id that put a render in the line (a refine step) waits
        // when its render waits; the rest of it (phase, done) stays its own to report.
        if (!j.render) {
          const mine = entries.get(j.id);
          const queued = !!(j.running && mine && mine.state === "waiting");
          return j.queued !== queued ? { ...j, queued, place: waitingIds.indexOf(j.id) + 1 } : j;
        }
        if (j.project !== key) return j;
        const e = entries.get(j.id);
        if (!e) return j;
        const running = e.state === "running";
        const own = running && progress && data.running === j.id ? progress : null;
        return {
          ...j,
          queued: e.state === "waiting" || e.state === "interrupted",
          place: waitingIds.indexOf(j.id) + 1,
          entry: e,
          paused: running && data.paused,
          stalled: false,
          ...(own ? {
            phase: own.phase, done: own.done, total: own.total, items: own.items, elapsed_ms: own.elapsed_ms,
            held: own.held || [], stopped_prompts: own.stopped_prompts || [], aborted: own.aborted,
            cancelling: j.cancelling || own.cancelled, holding: own.paused,
          } : {}),
        };
      });
      for (const e of adopted) {
        next.push({
          id: e.id, label: e.label, stage: "generate", running: true, queued: e.state === "waiting",
          cancelling: false, phase: null, done: 0, total: null, items: [], elapsed_ms: 0, problem: null,
          render: true, project: key, adopted: true, entry: e, place: waitingIds.indexOf(e.id) + 1,
          held: [], stopped_prompts: [], paused: false,
        });
      }
      return next;
    });
    // Ended, or gone from the line (taken off it), since the last look.
    for (const j of latest.current) {
      if (!j.render || j.project !== key || !j.running) continue;
      const e = entries.get(j.id);
      const wait = pending.current.get(j.id);
      if (e && e.state === "running" && wait && !wait.started) {
        wait.started = true;
        if (wait.onStart) wait.onStart();
      }
      if (e && ENDED.includes(e.state)) settleRender(j, e);
      else if (!e && !j.asking) {
        ended.current.add(j.id);
        forget(j.id);
        pending.current.delete(j.id);
        if (wait) wait.reject(cancelled("taken off the line"));
      }
    }
  };

  // Read the line, fast while anything in it is moving.
  useEffect(() => {
    let timer = null;
    let misses = 0;
    let stopped = false;
    // A look started while another was out (a control woke it) can answer first; only the
    // newest answer is applied, so an older one never turns the line back.
    let asked = 0;
    let applied = 0;
    const look = () => {
      clearTimeout(timer);
      const key = project.current;
      if (key == null) { timer = setTimeout(look, LINE_IDLE_MS); return; }
      const n = ++asked;
      api.renders.line()
        .then((data) => {
          misses = 0;
          if (n < applied) return;
          applied = n;
          applyLine(data, key);
        })
        .catch(() => {
          if (++misses >= STALL_AFTER) {
            setJobs((all) => all.map((j) => (j.render && j.running && !j.stalled ? { ...j, stalled: true } : j)));
          }
        })
        .finally(() => {
          // Only the newest look schedules the next, so a wake never starts a second loop.
          if (stopped || n !== asked) return;
          const data = lineRef.current;
          const busy = pending.current.size > 0
            || (data && data.entries.some((e) => e.state === "waiting" || e.state === "running"));
          timer = setTimeout(look, busy ? LINE_BUSY_MS : LINE_IDLE_MS);
        });
    };
    wakeLine.current = look;
    look();
    return () => { stopped = true; clearTimeout(timer); };
  }, []);

  // The app says which project is open: the line is that project's.
  const setProject = useCallback((key) => {
    if (project.current === key) return;
    const before = project.current;
    project.current = key;
    lineRef.current = null;
    setLine(null);
    // The renders of the project left behind go on in its line on the server; the page stops
    // following them here and finds them again when that project is opened.
    for (const j of latest.current) {
      if (j.render && j.project === before && j.running) {
        const wait = pending.current.get(j.id);
        pending.current.delete(j.id);
        forget(j.id);
        if (wait) wait.reject(cancelled("left running in its own project"));
      }
    }
    wakeLine.current();
  }, []);

  const trackRender = (label, opts) => {
    const id = opts.id || newId();
    const key = project.current;
    live.current.add(id);
    if (opts.onId) opts.onId(id);
    // Until the line answers, it waits only if something is already running or waiting there.
    const data = lineRef.current;
    const behind = !!(data && data.entries.some((e) => e.state === "running" || e.state === "waiting"));
    setJobs((all) => [...all, {
      id, label, stage: opts.stage || null, running: true, queued: behind, cancelling: false,
      phase: null, done: 0, total: null, items: [], elapsed_ms: 0, problem: null,
      render: true, project: key, asking: true, place: 0, held: [], stopped_prompts: [], paused: false,
    }]);
    const result = new Promise((resolve, reject) => {
      pending.current.set(id, { resolve, reject, outcome: opts.outcome, onStart: opts.onStart, started: false });
    });
    api.renders.submit(opts.render.kind, opts.render.body, label, id)
      .then(() => { change(id, (j) => ({ ...j, asking: false })); wakeLine.current(); })
      .catch((error) => {
        // Refused at once (no prompts, no such preset): it never went into the line.
        const wait = pending.current.get(id);
        pending.current.delete(id);
        forget(id);
        if (wait) wait.reject(error);
      });
    return result;
  };

  // opts.stage: which stage shows this job in full; opts.tab: which generate tab it belongs to,
  // so another tab's same stage neither shows it nor waits on it. opts.outcome(result): a
  // sentence when the finished job has something to flag, else nothing.
  // opts.render: {kind, body}: a render. It goes into the project's line instead of being
  // run here; `run` is not called. opts.onStart() hears when its turn comes.
  // opts.onId(id): told the job's id at once, so a caller can stop it before it starts.
  // opts.id: follow a job the server opened under an id of its own (a refine loop's step).
  const track = useCallback((label, run, opts = {}) => {
    if (opts.render) return trackRender(label, opts);
    const id = opts.id || newId();
    live.current.add(id);
    if (opts.onId) opts.onId(id);
    setJobs((all) => [...all, {
      id, label, stage: opts.stage || null, tab: opts.tab ?? null, running: true, queued: false, cancelling: false,
      phase: null, done: 0, total: null, items: [], elapsed_ms: 0, problem: null,
    }]);

    let timer = null;
    let misses = 0;
    const flag = (stalled) =>
      change(id, (j) => (j.stalled !== stalled ? { ...j, stalled } : j));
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

    const settle = (result) => {
      clearInterval(timer);
      finish(id, opts.stage, opts.outcome ? opts.outcome(result) : null);
    };

    let promise;
    try {
      // Raced with a way out: a request that never answers would otherwise hold its job for
      // ever. The request itself is left to finish or fail on its own.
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
  }, []);

  // ---- controls ----------------------------------------------------------------------

  const adopt = (data) => { if (data && data.entries) applyLine(data, project.current); };

  // The job a control belongs to; with no id, the newest one running (not waiting).
  // For a render, stop means "after the image it is on"; `abort` stops it at once.
  const cancel = useCallback((id) => {
    const all = latest.current;
    const current = id
      ? all.find((j) => j.id === id)
      : [...all].reverse().find((j) => j.running && !j.queued);
    if (!current || !current.running) return;
    if (current.render) {
      if (current.queued) {
        api.renders.remove(current.id).then(adopt).catch((e) => showBanner.error(e));
      } else {
        api.renders.stopOne(current.id, false).catch((e) => showBanner.error(e));
      }
      change(current.id, (j) => ({ ...j, cancelling: true }));
      return;
    }
    // With the server not answering there is nothing to ask it to stop: stop waiting instead.
    if (current.stalled && givingUp.current.has(current.id)) {
      givingUp.current.get(current.id)();
      return;
    }
    api.cancelJob(current.id).catch((e) => showBanner.error(e));
    change(current.id, (j) => ({ ...j, cancelling: true }));
  }, [showBanner]);

  const renders = {
    setProject,
    pause: useCallback(() => api.renders.pause().then(adopt), []),
    resume: useCallback(() => api.renders.resume().then(adopt), []),
    // Stop the render now, interrupting the image ComfyUI is on.
    abort: useCallback((id) => {
      change(id, (j) => ({ ...j, cancelling: true, aborting: true }));
      return api.renders.stopOne(id, true).then(() => wakeLine.current());
    }, []),
    // The whole line: the running render (now, or after its image) and everything waiting.
    stopAll: useCallback((now = true) => api.renders.stop({ now, clear: true }).then(adopt), []),
    // What a restart left in the line, thrown away.
    clear: useCallback(() => api.renders.stop({ now: false, clear: true }).then(adopt), []),
    prompt: useCallback((id, promptIndex, action) =>
      api.renders.prompt(id, promptIndex, action).then((progress) =>
        change(id, (j) => ({ ...j, held: progress.held || [], stopped_prompts: progress.stopped_prompts || [] }))), []),
  };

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
  // Whether this page is still following a job, by id.
  const isLive = useCallback((id) => live.current.has(id), []);
  // A render waiting its turn is listed by the stage's own panel, not as a strip each.
  const strips = jobs.filter((j) => j.stage !== visible.current && !(j.render && j.queued && j.running));
  const waiting = jobs.filter((j) => j.render && j.queued && j.running).length;
  const view = useCallback((stage) => viewer.current && viewer.current(stage), []);

  return html`<${ProgressContext.Provider} value=${track}>
    <${JobContext.Provider} value=${{ jobs, line, cancel, show, dismiss, setViewer, isLive, renders, strips, waiting, view }}>
      ${children}
    <//>
  <//>`;
}

// The title bar's pill: the jobs whose stage is not on screen, the first one's progress as a
// ring, a click opens the list of strips. It is a part of the bar's row, so it takes its own
// room beside activity and the log and covers nothing. Red while a job waits to be looked at.
export function JobsPill() {
  const { strips, waiting, view, cancel, dismiss, renders } = useContext(JobContext);
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  useClickAway(box, () => setOpen(false), open);
  useKeys((e, key) => (key === "escape" ? (setOpen(false), true) : false), { active: open, typing: "escape" });
  useEffect(() => { if (strips.length === 0) setOpen(false); }, [strips.length]);
  if (strips.length === 0) return null;

  const first = strips.find((j) => j.problem) || strips.find((j) => j.running && !j.queued) || strips[0];
  const bad = strips.some((j) => j.problem);
  const known = first.total != null && first.total > 0;
  const percent = percentOf(first.done, first.total);
  const text = first.problem ? "needs a look" : first.queued ? `${first.label} · waiting`
    : first.paused ? `${first.label} · paused` : known ? `${first.label} ${first.done} / ${first.total}` : first.label;
  const more = strips.length - 1;
  return html`<span class="jobs" ref=${box}>
    <button type="button" class=${"jobs-pill" + (bad ? " bad" : first.paused ? " held" : "")} aria-expanded=${open}
      aria-haspopup="true" aria-label=${`running jobs: ${text}` + (more ? `, ${more} more` : "")}
      title=${first.problem || first.label} onClick=${() => setOpen(!open)}>
      <${IconRing} className="jobs-ring" percent=${first.running ? percent : 100} spin=${first.running && !known} />
      <span class="jobs-text">${text}</span>
      ${more > 0 && html`<span class="jobs-more">+${more}</span>`}
    </button>
    ${open && html`<div class="jobs-pop" role="region" aria-label="running jobs">
      ${strips.map((j) => html`<${Strip} key=${j.id} job=${j} waiting=${j.render ? waiting : 0}
        onView=${j.stage && view ? () => { setOpen(false); view(j.stage); } : null}
        onCancel=${() => cancel(j.id)}
        onPause=${j.render && j.running ? (j.paused ? renders.resume : renders.pause) : null}
        onAbort=${j.render && j.running ? () => renders.abort(j.id) : null}
        onDismiss=${() => dismiss(j.id)} />`)}
    </div>`}
  </span>`;
}


// What the strip says about a job, kept apart from the markup so it can be checked
// without a running job. idleMs is how long the count has stood still.
export function stripDetail(job, idleMs) {
  const known = job.total != null && job.total > 0;
  const counted = job.running && known && job.items.length === 0;
  const slow = counted && !job.stalled && idleMs >= SLOW_AFTER_MS;
  const percent = percentOf(job.done, job.total);
  const failed = job.items.filter((i) => i.status === "failed").length;
  const running = job.items.find((i) => i.status === "running");
  let detail = "";
  if (job.running && known) {
    detail = job.items.some((i) => "image_index" in i)
      ? (job.paused ? `paused at ${job.done} / ${job.total}` : `image ${Math.min(job.done + 1, job.total)} / ${job.total}` +
        (running && running.steps ? ` · step ${running.step} / ${running.steps}` : "")) +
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

function Strip({ job, waiting, onView, onCancel, onPause, onAbort, onDismiss }) {
  const moved = useRef({ done: job.done, at: Date.now() });
  if (moved.current.done !== job.done) moved.current = { done: job.done, at: Date.now() };
  const { detail, slow, percent, known } = stripDetail(job, Date.now() - moved.current.at);
  const live = job.running && !job.queued;
  return html`<div class=${"jstrip" + (job.problem ? " bad" : job.paused ? " held" : slow ? " slow" : "")} role="status">
    <div class="jstrip-bar" role="progressbar" aria-label=${job.label}
        aria-valuemin="0" aria-valuemax="100" aria-valuenow=${known ? percent : null}>
      <span class=${"jstrip-fill" + (known || !job.running ? "" : " indeterminate")}
            style=${known || !job.running ? `width: ${job.running ? percent : 100}%` : null}></span>
    </div>
    <div class="jstrip-row">
      <span class="jdot"></span>
      <span class="jstrip-title">${job.problem || (job.paused ? `${job.label} · paused` : job.label)}</span>
      <span class="jstrip-detail">${job.queued ? "waiting for the one before" : detail}</span>
      ${waiting > 0 && live && html`<span class="jstrip-detail">+ ${waiting} waiting</span>`}
      <span class="grow"></span>
      ${live && html`<span class="mono">${clock(job.elapsed_ms)}</span>`}
      ${live && onPause && html`<button type="button" class="icon-btn" title=${job.paused ? "resume" : "pause after this image"}
        aria-label=${job.paused ? "resume rendering" : "pause rendering"} onClick=${onPause}>
        ${job.paused ? html`<${IconPlay} size="sm" />` : html`<${IconPause} size="sm" />`}</button>`}
      ${live && onAbort && html`<button type="button" class="icon-btn danger" title="stop now" aria-label="stop rendering now"
        disabled=${job.cancelling} onClick=${onAbort}><${IconStop} size="sm" /></button>`}
      ${job.queued && html`<button class="btn tonal small" onClick=${onCancel}>cancel</button>`}
      ${onView && html`<button class="btn text small" onClick=${onView}>view</button>`}
      ${!job.running && html`<button class="btn tonal small" onClick=${onDismiss}>dismiss</button>`}
    </div>
  </div>`;
}

/**
 * `track(label, run, opts)`: runs `run(progressId)` with the progress bar following it. With
 * `opts.render` (the render line's `{kind, body}`) there is no `run`: the job goes on the line.
 * @returns {(<T>(label: string, run: (progressId: string) => Promise<T>, opts?: { stage?: string, tab?: string | null, id?: string, onId?: (id: string) => void }) => Promise<T>) & (<T = any>(label: string, run: null, opts: { stage?: string, tab?: string | null, id?: string, render: unknown, onId?: (id: string) => void }) => Promise<T>)}
 */
export function useProgress() {
  return useContext(ProgressContext);
}

// The newest job this stage started, plus the controls. Calling it also tells
// the provider this stage is on screen, so the strip steps aside. With opts.tab, only
// the jobs started in that generate tab count.
export function useJob(stage, opts = {}) {
  const { jobs, line, cancel, show, dismiss, setViewer, renders } = useContext(JobContext);
  useEffect(() => show(stage), [stage]);
  // Jobs waiting their turn are listed apart: the stage's panel is for the one
  // that is actually going.
  const mine = jobs.filter((j) => j.stage === stage && (opts.tab == null || j.tab === opts.tab));
  const job = [...mine].reverse().find((j) => !j.queued) || null;
  const queued = mine.filter((j) => j.queued && j.running).sort((a, b) => (a.place || 0) - (b.place || 0));
  // With no id, this stage's own newest job (a waiting one counts). The provider's no-id fallback is
  // the newest running job of any stage, which is never what a stage's stop button means.
  const stop = (id) => {
    const own = typeof id === "string" ? id : (job || queued[queued.length - 1] || {}).id;
    if (own) cancel(own);
  };
  return { job, queued, cancel: stop, dismiss, setViewer, line, renders };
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

export function useViewer(fn) {
  const { setViewer } = useContext(JobContext);
  useEffect(() => { setViewer(fn); });
}

// The open project's render line, for the app: it says which project is open (`key`, null
// for none), and gets the line back, with what to do about renders a restart left in it.
export function useRenderLine(key) {
  const { line, renders } = useContext(JobContext);
  useEffect(() => { renders.setProject(key); }, [key]);
  return { line, resume: renders.resume, clear: renders.clear };
}
