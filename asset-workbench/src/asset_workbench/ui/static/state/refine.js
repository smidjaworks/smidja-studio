"use strict";

// The refine loops, one per prompt being refined: render it, have a vision model describe what
// came out, have the writer propose a prompt closer to what is wanted, then wait for the user (or,
// in auto-run, go round again). Each step is a tracked job under the "refine" stage, so it shows in
// the activity bar and strip, and the render goes through the render queue.
//
// The loops live in a provider at the root and not in the panel, so closing the panel, or going to
// another step, leaves a round running. The prompt row shows how it is getting on and, when it
// ends, the proposal (see stages/prompts.js); the panel is only drawing. A loop is found again by
// its prompt's label, which is what survives the page building its rows afresh.

import { createContext } from "../vendor/preact.module.js";
import { useCallback, useContext, useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useJobs, useProgress } from "./progress.js";
import * as api from "../lib/api.js";

export const MAX_AUTO = 5;
const NOTICE_MS = 12000;
// The same question as the "All details" preset, used if the presets cannot be read.
const FALLBACK_QUESTION =
  "Describe this image so that someone could recreate it with an image generator. " +
  "Cover, as separate lines where they apply: subject, features, pose, style, palette and lighting.";

// How a chosen picture is named to the describe route.
const pictureBody = (picked) =>
  picked.kind === "render" ? { render_id: picked.id }
    : picked.kind === "library" ? { library_id: picked.id }
    : picked.kind === "reference" ? { reference: picked.id }
    : { upload: { name: picked.name, data: picked.data } };

export const differing = (lines) => lines.filter((l) => l.verdict === "differs").length;

// Whether auto-run should go round again: there is a proposal that is not the prompt just tried,
// something still differs (or the writer gave no verdicts to say otherwise), and none was used before.
export function worthAnotherRound(round, rounds) {
  if (!round.proposal || round.unchanged) return false;
  if (round.lines.length > 0 && differing(round.lines) === 0) return false;
  const norm = (s) => s.toLowerCase().replace(/\s+/g, " ").trim();
  return !rounds.some((r) => norm(r.prompt) === norm(round.proposal));
}

// The pipeline is part of it: another model's description of the same picture is not the same answer.
export const pictureKey = (picture, workflow) => `${picture.kind}:${picture.id}|${workflow || ""}`;

export const isBusy = (s) => s.step === "render" || s.step === "describe" || s.step === "improve";

// What the row keeps (see prompts_stage.clean_refine): the panel's settings, the picture's
// description, and every round so far. `form` is the panel's fields as they were last handed over.
export function recordOf(s, form = s.form) {
  return {
    target: form.target.trim(), keep: form.keep, per: form.per, same_seed: form.same_seed,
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

let sessionSeq = 0;
function newSession(label, slot, initial) {
  return {
    id: `rf${++sessionSeq}`, label, slot,
    form: formOf(initial),
    rounds: initial ? initial.rounds.map((r, i) => ({ ...r, n: i + 1 })) : [],
    step: initial && initial.rounds.length ? "awaiting" : "idle", // idle | render | describe | improve | awaiting | failed
    failure: null,
    auto: null, // rounds left to run unasked, or null
    stopped: false,
    jobId: null,
    // The picture to match, described once: { key, items }, and the stored copy the server made of it.
    reference: initial && initial.picture
      ? { key: `reference:${initial.picture.file.split("/").pop()}|${initial.workflow || ""}`, items: initial.picture_items }
      : null,
    stored: initial ? initial.picture : null,
    question: null,
    made: initial ? initial.rounds.length : 0, // rounds so far, for numbering
    open: false, // its panel is on screen
    unseen: false, // ended while its panel was shut, and not looked at since
    wantsOpen: false, // asked for from the toast; the prompts step opens the panel when it has the row
    changed: 0, // bumped when the rounds change, so the prompts step knows to keep them on the row
    synced: 0,
  };
}

const RefineContext = createContext(null);

export function RefineProvider({ children }) {
  const track = useProgress();
  const { jobs, cancel } = useJobs();
  const sessions = useRef([]);
  const [, tick] = useState(0);
  const [notice, setNotice] = useState(null);
  const opener = useRef(null);
  const latestCancel = useRef(cancel);
  latestCancel.current = cancel;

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
  const ended = (s, text) => {
    if (s.open) return;
    update(s, { unseen: true });
    setNotice({ id: s.id, text: `${s.label}: ${text}` });
  };

  const fail = (s, at, error) => {
    update(s, { failure: { step: at, message: error && error.message ? error.message : String(error) }, step: "failed" });
    ended(s, `refine stopped at ${at}`);
  };
  const aborted = (s, error) => s.stopped || (error && error.cancelled);
  const tracked = (s, label, run, opts = {}) =>
    track(label, run, { stage: "refine", ...opts, onId: (id) => { s.jobId = id; } });

  // The prompt's number in the list the server renders from. The page may have culled or applied
  // since the round before; the label finds it, and the number it had settles a tie.
  const resolveSlot = async (s) => {
    try {
      const listed = (await api.prompts.read()).prompts.filter((p) => p.prompt.trim());
      const at = listed.map((p, i) => (p.label === s.label ? i : -1)).filter((i) => i >= 0);
      if (at.length) s.slot = at.includes(s.slot) ? s.slot : at[0];
    } catch (error) {
      /* the number it had is the best left */
    }
    return s.slot;
  };

  // `workflow` is the pipeline chosen in the panel; null leaves the choice to the server's default.
  const describeOnce = async (s, body, label, workflow) => {
    const data = await tracked(s, label, (id) => api.describe.run({
      ...body, question: s.question, shape: "labelled", detail: "normal", temperature: 0.2, workflow: workflow || null,
    }, id));
    return { items: data.items.map(({ label: l, text }) => ({ label: l, text })), reference: data.reference };
  };

  // One round with these words. Returns the finished round, or null if it stopped or failed.
  const runRound = async (s, { prompt, target, picture, keep, per, seed, workflow, rules }) => {
    let at = "render";
    update(s, { stopped: false, failure: null, step: "render", unseen: false });
    try {
      if (!s.question) {
        const state = await api.describe.state();
        if (!state.workflow) throw new Error("no describe pipeline is set up; add one in settings, or use the bundled starter");
        const preset = state.presets.find((p) => p.id === "all");
        s.question = preset ? preset.text : FALLBACK_QUESTION;
      }
      const slot = await resolveSlot(s);
      const rendered = await tracked(s, "rendering for refine",
        (id) => api.generate.prompts({ indices: [slot], count: per, text: prompt, seed }, id), { exclusive: "render" });
      const ids = rendered.run_image_ids || [];
      if (ids.length === 0) throw new Error("the render made no images");
      // A stop pressed during the render lets it finish what it had; nothing after it should run.
      if (s.stopped) throw Object.assign(new Error("stopped"), { cancelled: true });

      at = "describe";
      update(s, { step: "describe" });
      // The picture to match is described once, and again only if a different one is chosen.
      if (picture && (!s.reference || s.reference.key !== pictureKey(picture, workflow))) {
        const described = await describeOnce(s, pictureBody(picture), "describing the picture to match", workflow);
        // What is kept is the project's own copy of it, which outlives a render that is later discarded.
        update(s, {
          reference: { key: pictureKey(picture, workflow), items: described.items },
          stored: described.reference ? { file: described.reference, name: picture.name } : null,
        });
      }
      if (!picture) update(s, { reference: null, stored: null });
      const seen = [];
      for (const id of ids) {
        if (s.stopped) throw Object.assign(new Error("stopped"), { cancelled: true });
        seen.push((await describeOnce(s, { render_id: id }, "describing a render", workflow)).items);
      }

      at = "improve";
      update(s, { step: "improve" });
      const improved = await tracked(s, "improving the prompt", (id) => api.prompts.refine({
        target, prompt, seen, keep, rules: rules || "", reference: s.reference ? s.reference.items : null,
      }, id));

      const round = {
        n: ++s.made, prompt, ids, seen, per, seed, workflow: workflow || null,
        proposal: improved.prompt, reason: improved.reason, lines: improved.lines,
        unchanged: improved.unchanged, note: improved.note,
      };
      update(s, { rounds: [...s.rounds, round], step: "awaiting", changed: s.changed + 1 });
      return round;
    } catch (error) {
      if (aborted(s, error)) update(s, { step: at === "render" ? (s.rounds.length ? "awaiting" : "idle") : "awaiting" });
      else fail(s, at, error);
      return null;
    }
  };

  // Round after round without asking, while it is worth it and rounds are left.
  const runAuto = async (s, settings, left) => {
    let current = settings;
    let last = null;
    for (let i = 0; i < left; i += 1) {
      update(s, { auto: left - i });
      const history = s.rounds;
      const round = await runRound(s, current);
      if (!round) break;
      last = round;
      if (i === left - 1 || !worthAnotherRound(round, history)) break;
      current = { ...current, prompt: round.proposal };
    }
    update(s, { auto: null });
    return last;
  };

  // A run from the panel: the form as it stands goes with it, so a round that ends with the panel
  // shut is kept on the row with the settings it was run with.
  const run = async (s, form, settings, rounds) => {
    s.form = form;
    const round = rounds > 1 ? await runAuto(s, settings, rounds) : await runRound(s, settings);
    if (round) ended(s, round.unchanged || !round.proposal ? "refine finished, nothing to change" : "the writer has a new prompt");
  };

  const stop = (s) => {
    update(s, { stopped: true });
    if (s.jobId) latestCancel.current(s.jobId);
  };

  // Ask the writer again for a round, with the keep list as it is now.
  const improveAgain = async (s, { target, keep, rules }, round) => {
    // An earlier stop must not make a real failure here look like another stop.
    update(s, { stopped: false, step: "improve", failure: null });
    try {
      const improved = await tracked(s, "improving the prompt", (id) => api.prompts.refine({
        target, prompt: round.prompt, seen: round.seen, keep, rules: rules || "",
        reference: s.reference ? s.reference.items : null,
      }, id));
      update(s, {
        rounds: s.rounds.map((r) => (r.n === round.n ? {
          ...r, proposal: improved.prompt, reason: improved.reason, lines: improved.lines,
          unchanged: improved.unchanged, note: improved.note,
        } : r)),
        step: "awaiting", changed: s.changed + 1,
      });
    } catch (error) {
      if (aborted(s, error)) update(s, { step: "awaiting" }); else fail(s, "improve", error);
    }
  };

  // The loop for a prompt, if one was started since the page loaded. Labels are nearly always
  // unique; when they are not, the one rendering under this number wins.
  const find = (label, slot) => {
    const all = sessions.current.filter((s) => s.label === label);
    return all.find((s) => s.slot === slot) || all[0] || null;
  };
  const ensure = (label, slot, initial) => {
    let s = find(label, slot);
    if (!s) {
      s = newSession(label, slot, initial);
      sessions.current = [...sessions.current, s];
    }
    return s;
  };
  // Another project: its prompts are not these, so whatever was running for these stops.
  const reset = useCallback(() => {
    for (const s of sessions.current) if (isBusy(s)) { s.stopped = true; if (s.jobId) latestCancel.current(s.jobId); }
    sessions.current = [];
    setNotice(null);
    tick((n) => n + 1);
  }, []);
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
    sessions: sessions.current, find, ensure, update, run, stop, improveAgain, reset, setOpener, jobOf,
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
  reset() {}, setOpener() {}, jobOf: () => null,
};

export function useRefineLoops() {
  return useContext(RefineContext) || NO_REFINE;
}
