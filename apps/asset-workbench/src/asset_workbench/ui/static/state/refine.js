"use strict";

// The refine loops, one per prompt being refined: render it, have a vision model describe what
// came out, have the writer propose a prompt closer to what is wanted, then wait for the user (or,
// in auto-run, go round again).
//
// The loops run on the server (services/refine_runner.py), each in its own project, so a reload
// or a switch to another project leaves a round running, and a round a stopped server cut off
// comes back as "interrupted", to resume or discard. This is the page's view of them: it reads
// the active project's loops (GET /refine), polls while one runs, and asks the server to run,
// stop, resume or ask again. Each step's job is followed like any other, so it shows in the
// activity bar and strip. A loop is found again by its prompt's label, which is what survives
// the page building its rows afresh.

import { createContext } from "../vendor/preact.module.js";
import { useCallback, useContext, useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useJobs, useProgress } from "./progress.js";
import * as api from "../lib/api.js";

export const MAX_AUTO = 5;
const NOTICE_MS = 12000;
const POLL_MS = 700;

export const differing = (lines) => lines.filter((l) => l.verdict === "differs").length;

// Whether auto-run should go round again (the server decides it the same way; kept for the panel).
export function worthAnotherRound(round, rounds) {
  if (!round.proposal || round.unchanged) return false;
  if (round.lines.length > 0 && differing(round.lines) === 0) return false;
  const norm = (s) => s.toLowerCase().replace(/\s+/g, " ").trim();
  return !rounds.some((r) => norm(r.prompt) === norm(round.proposal));
}

export const pictureKey = (picture, workflow) => `${picture.kind}:${picture.id}|${workflow || ""}`;

export const isBusy = (s) => s.step === "render" || s.step === "describe" || s.step === "improve";

// What the row keeps (see prompts_stage.clean_refine): the panel's settings, the picture's
// description, and every round so far. `form` is the panel's fields as they were last handed over.
export function recordOf(s, form = s.form) {
  return {
    target: (form.target || "").trim(), keep: form.keep || [], per: form.per, same_seed: form.same_seed,
    seed: form.seed, workflow: form.workflow || null,
    picture: form.picture ? s.stored : null,
    picture_items: form.picture && s.reference ? s.reference.items : [],
    rounds: s.rounds.map(({ n, per: _per, seed: _seed, ...round }) => round),
  };
}

// The form a row's kept history starts the panel on.
const formOf = (initial) => ({
  target: initial ? initial.target : "", keep: initial ? initial.keep : [], per: initial ? initial.per : 2,
  same_seed: initial ? initial.same_seed : true,
  // Fixed for the whole session, so a change between rounds comes from the words.
  seed: initial && initial.seed != null ? initial.seed : Math.floor(Math.random() * 1_000_000_000),
  workflow: initial ? initial.workflow || "" : "",
  picture: initial ? initial.picture : null,
});

// A loop the server does not have yet: a row's kept rounds, until one is run.
let localSeq = 0;
function localSession(label, slot, initial) {
  return {
    id: `local-${++localSeq}`, local: true, label, slot,
    form: formOf(initial),
    rounds: initial ? initial.rounds.map((r, i) => ({ ...r, n: i + 1 })) : [],
    step: initial && initial.rounds.length ? "awaiting" : "idle",
    failure: null, auto: null, jobId: null, phase: null,
    reference: initial && initial.picture
      ? { key: `reference:${initial.picture.file.split("/").pop()}|${initial.workflow || ""}`, items: initial.picture_items }
      : null,
    stored: initial ? initial.picture : null,
    made: initial ? initial.rounds.length : 0,
    open: false, // its panel is on screen
    unseen: false, // ended while its panel was shut, and not looked at since
    wantsOpen: false, // asked for from the toast; the prompts step opens the panel when it has the row
    changed: 0, // bumped when the rounds change, so the prompts step knows to keep them on the row
    synced: 0,
    stopped: false,
  };
}

// The server's loop, onto the page's object for it (kept, so the panel holding it sees the change).
function absorb(s, server) {
  const roundsBefore = JSON.stringify(s.rounds);
  Object.assign(s, {
    id: server.id, local: false, label: server.label, slot: server.slot,
    rounds: server.rounds, step: server.step, failure: server.failure, auto: server.auto,
    jobId: server.job_id, phase: server.phase, reference: server.reference, stored: server.stored,
    made: server.made, pending: server.pending,
  });
  // The panel's form is the page's while it is open; the server's otherwise.
  if (!s.open && server.form) s.form = { ...s.form, ...server.form, seed: server.form.seed ?? s.form.seed };
  if (!isBusy(s)) s.stopped = false;
  if (JSON.stringify(s.rounds) !== roundsBefore) s.changed += 1;
}

const RefineContext = createContext(null);

export function RefineProvider({ children }) {
  const track = useProgress();
  const { jobs } = useJobs();
  const sessions = useRef([]);
  const [, tick] = useState(0);
  const [notice, setNotice] = useState(null);
  const opener = useRef(null);
  const followed = useRef(new Map()); // job id -> how to settle its tracked promise
  const project = useRef(0); // bumped on a switch, so an answer for the last project is dropped

  const update = useCallback((s, patch) => {
    Object.assign(s, patch);
    tick((n) => n + 1);
  }, []);

  useEffect(() => {
    if (!notice) return undefined;
    const t = setTimeout(() => setNotice(null), NOTICE_MS);
    return () => clearTimeout(t);
  }, [notice]);

  // A loop that ended with nobody watching says so wherever the user is.
  const ended = (s) => {
    if (s.open) return;
    s.unseen = true;
    const last = s.rounds[s.rounds.length - 1];
    const text = s.step === "failed" && s.failure ? `refine stopped at ${s.failure.step}`
      : s.step === "interrupted" ? "refine was cut off; resume or discard it"
      : !last || last.unchanged || !last.proposal ? "refine finished, nothing to change" : "the writer has a new prompt";
    setNotice({ id: s.id, text: `${s.label}: ${text}` });
  };

  // Each step's job is followed as one of the page's own, under the id the server opened it with.
  const follow = (s) => {
    if (!s.jobId || followed.current.has(s.jobId)) return;
    const id = s.jobId;
    track(s.phase || "refining", () => new Promise((resolve) => followed.current.set(id, resolve)),
      { stage: "refine", id });
  };
  const settleJobs = () => {
    const live = new Set(sessions.current.filter(isBusy).map((s) => s.jobId));
    for (const [id, resolve] of followed.current) {
      if (!live.has(id)) { resolve(); followed.current.delete(id); }
    }
  };

  const load = useCallback(() => {
    const asked = project.current;
    return api.refine.list().then((data) => {
      if (asked !== project.current) return;
      for (const server of data.sessions) {
        const s = sessions.current.find((x) => x.id === server.id)
          || sessions.current.find((x) => x.local && x.label === server.label);
        if (s) {
          const was = isBusy(s);
          const made = s.rounds.length;
          absorb(s, server);
          // A stop ends a round with nothing to say; a new round, a failure or a cut-off one is news.
          if (was && !isBusy(s) && (s.rounds.length > made || s.step === "failed" || s.step === "interrupted")) ended(s);
        } else {
          const fresh = localSession(server.label, server.slot, null);
          absorb(fresh, server);
          // A round cut off while no page was watching is news.
          if (fresh.step === "interrupted") fresh.unseen = true;
          sessions.current = [...sessions.current, fresh];
        }
      }
      for (const s of sessions.current) if (isBusy(s)) follow(s);
      settleJobs();
      tick((n) => n + 1);
    }).catch(() => {});
  }, []);

  // Polled while a loop runs, here or (after a reload) found running on the server.
  const anyBusy = sessions.current.some(isBusy);
  useEffect(() => {
    if (!anyBusy) return undefined;
    const timer = setInterval(load, POLL_MS);
    return () => clearInterval(timer);
  }, [anyBusy, load]);

  const fail = (s, at, error) =>
    update(s, { failure: { step: at, message: error && error.message ? error.message : String(error) }, step: "failed" });

  // A run from the panel: the form as it stands goes with it, so a round that ends with the panel
  // shut is kept on the row with the settings it was run with.
  const run = async (s, form, settings, rounds) => {
    s.form = form;
    update(s, { failure: null, unseen: false, stopped: false, step: "render" });
    try {
      const server = await api.refine.run({
        label: s.label, slot: s.slot, record: s.local ? recordOf(s) : null, form, settings, rounds,
      });
      absorb(s, server);
      tick((n) => n + 1);
      load();
    } catch (error) {
      fail(s, "render", error);
    }
  };

  const stop = (s) => {
    update(s, { stopped: true });
    if (!s.local) api.refine.stop(s.id).then(load).catch(() => {});
  };

  // Ask the writer again for a round, with the keep list as it is now.
  const improveAgain = async (s, { target, keep, rules }, round) => {
    update(s, { stopped: false, step: "improve", failure: null });
    try {
      absorb(s, await api.refine.improveAgain({ id: s.id, n: round.n, target, keep, rules }));
      tick((n) => n + 1);
      load();
    } catch (error) {
      fail(s, "improve", error);
    }
  };

  const resume = async (s) => {
    update(s, { unseen: false, failure: null });
    try {
      absorb(s, await api.refine.resume(s.id));
      tick((n) => n + 1);
      load();
    } catch (error) {
      fail(s, (s.pending && s.pending.at) || "render", error);
    }
  };
  const discard = (s) => {
    update(s, { unseen: false });
    api.refine.discard(s.id).then((server) => { absorb(s, server); tick((n) => n + 1); }).catch(() => {});
  };

  // The loop for a prompt, if there is one. Labels are nearly always unique; when they are not,
  // the one under this number wins.
  const find = (label, slot) => {
    const all = sessions.current.filter((s) => s.label === label);
    return all.find((s) => s.slot === slot) || all[0] || null;
  };
  const ensure = (label, slot, initial) => {
    let s = find(label, slot);
    if (!s) {
      s = localSession(label, slot, initial);
      sessions.current = [...sessions.current, s];
    }
    return s;
  };
  // Another project (or none): its loops are not these. They carry on on the server; the page lists
  // the new one's.
  const reset = useCallback((hasProject = true) => {
    project.current += 1;
    for (const resolve of followed.current.values()) resolve();
    followed.current.clear();
    sessions.current = [];
    setNotice(null);
    tick((n) => n + 1);
    if (hasProject) load();
  }, [load]);
  const show = (id) => {
    const s = sessions.current.find((x) => x.id === id);
    setNotice(null);
    if (!s) return;
    update(s, { wantsOpen: true });
    if (opener.current) opener.current();
  };
  const setOpener = useCallback((fn) => { opener.current = fn; }, []);
  const jobOf = (s) => (s && s.jobId ? jobs.find((j) => j.id === s.jobId) || null : null);

  const value = {
    sessions: sessions.current, find, ensure, update, run, stop, improveAgain, resume, discard, reset, setOpener, jobOf,
  };
  return html`<${RefineContext.Provider} value=${value}>
    ${children}
    ${notice && html`<div class="toast rf-notice" role="status">
      <span>${notice.text}</span>
      <button class="btn text small" onClick=${() => show(notice.id)}>show</button>
      <button class="icon-btn" title="dismiss" aria-label="dismiss" onClick=${() => setNotice(null)}>×</button>
    </div>`}
  <//>`;
}

const NO_REFINE = {
  sessions: [], find: () => null, ensure: () => null, update() {}, run() {}, stop() {}, improveAgain() {},
  resume() {}, discard() {}, reset() {}, setOpener() {}, jobOf: () => null,
};

export function useRefineLoops() {
  return useContext(RefineContext) || NO_REFINE;
}
