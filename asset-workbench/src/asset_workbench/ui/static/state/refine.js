"use strict";

// The refine loop for one prompt: render it, have a vision model describe what came out,
// have the writer propose a prompt closer to what is wanted, then wait for the user (or,
// in auto-run, go round again). Each step is a tracked job under the "refine" stage, so it
// shows in the activity bar and strip, and the render goes through the render queue.
//
// The loop lives here and not in the panel so closing the panel does not lose a round in
// flight, and so the panel is only drawing.

import { useRef, useState } from "../vendor/hooks.module.js";
import { useJob, useProgress } from "./progress.js";
import * as api from "../lib/api.js";

export const MAX_AUTO = 5;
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

// `slot` is the prompt's number in the rendered list; the stage commits its rows before opening
// the panel, so that number means what the page shows.
// The pipeline is part of it: another model's description of the same picture is not the same answer.
export const pictureKey = (picture, workflow) => `${picture.kind}:${picture.id}|${workflow || ""}`;

// `initial` is what the row's refine history kept (see prompts_stage.clean_refine): the rounds
// so far and the described picture, so reopening picks up where it stopped.
export function useRefine({ slot, rules, initial = null }) {
  const track = useProgress();
  const { job, queued, cancel } = useJob("refine");
  const [rounds, setRounds] = useState(() => (initial ? initial.rounds.map((r, i) => ({ ...r, n: i + 1 })) : []));
  const [step, setStep] = useState(initial && initial.rounds.length ? "awaiting" : "idle"); // idle | render | describe | improve | awaiting | failed
  const [failure, setFailure] = useState(null);
  const [auto, setAuto] = useState(null); // rounds left to run unasked, or null
  const stopped = useRef(false);
  // The picture to match, described once: { key, items }, and the stored copy the server made of it.
  const reference = useRef(initial && initial.picture
    ? { key: `reference:${initial.picture.file.split("/").pop()}|${initial.workflow || ""}`, items: initial.picture_items }
    : null);
  const [stored, setStored] = useState(initial ? initial.picture : null);
  const question = useRef(null);
  const made = useRef(initial ? initial.rounds.length : 0); // rounds so far, for numbering

  const fail = (at, error) => {
    setFailure({ step: at, message: error && error.message ? error.message : String(error) });
    setStep("failed");
  };
  const aborted = (error) => stopped.current || (error && error.cancelled);

  // `workflow` is the pipeline chosen in the panel; null leaves the choice to the server's default.
  const describeOnce = async (body, label, workflow) => {
    const data = await track(label, (id) => api.describe.run({
      ...body, question: question.current, shape: "labelled", detail: "normal", temperature: 0.2, workflow: workflow || null,
    }, id), { stage: "refine" });
    return { items: data.items.map(({ label: l, text }) => ({ label: l, text })), reference: data.reference };
  };

  // One round with these words. Returns the finished round, or null if it stopped or failed.
  const runRound = async ({ prompt, target, picture, keep, per, seed, workflow }) => {
    let at = "render";
    stopped.current = false;
    setFailure(null);
    try {
      setStep("render");
      if (!question.current) {
        const state = await api.describe.state();
        if (!state.workflow) throw new Error("no describe pipeline is set up; add one in settings, or use the bundled starter");
        const preset = state.presets.find((p) => p.id === "all");
        question.current = preset ? preset.text : FALLBACK_QUESTION;
      }
      const rendered = await track("rendering for refine", (id) => api.generate.prompts({ indices: [slot], count: per, text: prompt, seed }, id),
        { stage: "refine", exclusive: "render" });
      const ids = rendered.run_image_ids || [];
      if (ids.length === 0) throw new Error("the render made no images");
      // A stop pressed during the render lets it finish what it had; nothing after it should run.
      if (stopped.current) throw Object.assign(new Error("stopped"), { cancelled: true });

      at = "describe";
      setStep("describe");
      // The picture to match is described once, and again only if a different one is chosen.
      if (picture && (!reference.current || reference.current.key !== pictureKey(picture, workflow))) {
        const described = await describeOnce(pictureBody(picture), "describing the picture to match", workflow);
        reference.current = { key: pictureKey(picture, workflow), items: described.items };
        // What is kept is the project's own copy of it, which outlives a render that is later discarded.
        setStored(described.reference ? { file: described.reference, name: picture.name } : null);
      }
      if (!picture) { reference.current = null; setStored(null); }
      const seen = [];
      for (const id of ids) {
        if (stopped.current) throw Object.assign(new Error("stopped"), { cancelled: true });
        seen.push((await describeOnce({ render_id: id }, "describing a render", workflow)).items);
      }

      at = "improve";
      setStep("improve");
      const improved = await track("improving the prompt", (id) => api.prompts.refine({
        target, prompt, seen, keep, rules: rules || "", reference: reference.current ? reference.current.items : null,
      }, id), { stage: "refine" });

      const round = {
        n: ++made.current, prompt, ids, seen, per, seed, workflow: workflow || null,
        proposal: improved.prompt, reason: improved.reason, lines: improved.lines,
        unchanged: improved.unchanged, note: improved.note,
      };
      setRounds((all) => [...all, round]);
      setStep("awaiting");
      return round;
    } catch (error) {
      if (aborted(error)) setStep(at === "render" ? "idle" : "awaiting");
      else fail(at, error);
      return null;
    }
  };

  // Round after round without asking, while it is worth it and rounds are left.
  const runAuto = async (settings, left) => {
    let current = settings;
    let history = rounds;
    for (let i = 0; i < left; i += 1) {
      setAuto(left - i);
      const round = await runRound(current);
      if (!round) break;
      history = [...history, round];
      if (i === left - 1 || !worthAnotherRound(round, history.slice(0, -1))) break;
      current = { ...current, prompt: round.proposal };
    }
    setAuto(null);
  };

  const stop = () => {
    stopped.current = true;
    cancel();
  };

  // Ask the writer again for the round on screen, with the keep list as it is now.
  const improveAgain = async ({ target, keep }, round) => {
    // An earlier stop must not make a real failure here look like another stop.
    stopped.current = false;
    setStep("improve");
    setFailure(null);
    try {
      const improved = await track("improving the prompt", (id) => api.prompts.refine({
        target, prompt: round.prompt, seen: round.seen, keep, rules: rules || "",
        reference: reference.current ? reference.current.items : null,
      }, id), { stage: "refine" });
      setRounds((all) => all.map((r) => (r.n === round.n ? {
        ...r, proposal: improved.prompt, reason: improved.reason, lines: improved.lines,
        unchanged: improved.unchanged, note: improved.note,
      } : r)));
      setStep("awaiting");
    } catch (error) {
      if (aborted(error)) setStep("awaiting"); else fail("improve", error);
    }
  };

  return {
    rounds, step, failure, auto, job, waiting: queued.length, stored,
    pictureItems: () => (reference.current ? reference.current.items : []),
    busy: step === "render" || step === "describe" || step === "improve",
    runRound, runAuto, improveAgain, stop,
  };
}
