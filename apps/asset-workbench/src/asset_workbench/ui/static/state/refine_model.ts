// What a refine loop is on the page (state/refine.tsx holds them): the object a prompt's panel
// draws, made from a row's kept history or from the server's loop, and the record a row keeps.
// Pure apart from the loop's own fields, which `absorb` writes in place on purpose: the panel
// holding the object sees the change.

import { t, tw, w } from "../lib/i18n.js";

export const MAX_AUTO = 5;

const STEP_NAME: Record<string, string> = { render: w("render"), describe: w("describe"), improve: w("improve") };
// A step's name, as a failure says where it stopped.
export const stepName = (step: string): string => tw(STEP_NAME[step] ?? step);

// The picture a loop compares against, as the project keeps it.
export type RefinePicture = { file: string; name: string };
// A picture chosen in the panel's picker, as the describe step takes it.
export type ChosenPicture = { kind: string; id?: string; name: string; preview: string; detail?: string; data?: string };
// The form's picture: one chosen, or the stored copy from an earlier visit.
export type FormPicture = ChosenPicture | RefinePicture;
// A round of a loop on the page; every one carries its number (localLoop numbers a row's, the
// server its own).
export type RefineRound = Schema<"RefineRound"> & { n: number; per?: number | null; seed?: number | null };
// What a row keeps (see prompts_stage.clean_refine).
export type RefineRecord = Schema<"Refine">;
type ServerLoop = Schema<"RefineSession">;
export type RefineStep = ServerLoop["step"];

// The panel's fields, as they were last handed over.
export type RefineForm = {
  target: string;
  keep: string[];
  per: number;
  same_seed: boolean;
  seed: number | null;
  workflow: string | null;
  picture: FormPicture | null;
};

export type RefineLoop = {
  id: string;
  local: boolean;
  label: string;
  slot: number | null; // null on a row the server has not numbered yet
  form: RefineForm;
  rounds: RefineRound[];
  step: RefineStep;
  failure: { step: string; message: string } | null;
  auto: number | null | undefined;
  jobId: string | null | undefined;
  phase: string | null | undefined;
  reference: { key?: string; items?: Schema<"Line">[] } | null | undefined;
  stored: RefinePicture | null;
  made: number;
  pending?: { at?: string; ids?: string[] } | null;
  open: boolean; // its panel is on screen
  unseen: boolean; // ended while its panel was shut, and not looked at since
  wantsOpen: boolean; // asked for from the toast; the prompts step opens the panel when it has the row
  changed: number; // bumped when the rounds change, so the prompts step knows to keep them on the row
  synced: number;
  stopped: boolean;
};

export const differing = (lines: ReadonlyArray<{ verdict: string }>): number =>
  lines.filter((line) => line.verdict === "differs").length;

export const isBusy = (loop: Pick<RefineLoop, "step">): boolean =>
  loop.step === "render" || loop.step === "describe" || loop.step === "improve";

// What the row keeps (see prompts_stage.clean_refine): the panel's settings, the picture's
// description, and every round so far. `form` is the panel's fields as they were last handed over.
export function recordOf(loop: RefineLoop, form: RefineForm = loop.form): RefineRecord {
  return {
    target: (form.target || "").trim(), keep: form.keep || [], per: form.per, same_seed: form.same_seed,
    seed: form.seed, workflow: form.workflow || null,
    picture: form.picture ? loop.stored : null,
    picture_items: form.picture && loop.reference ? loop.reference.items || [] : [],
    rounds: loop.rounds.map(({ n: _n, per: _per, seed: _seed, ...round }) => round),
  };
}

// The form a row's kept history starts the panel on.
const formOf = (initial: RefineRecord | null): RefineForm => ({
  target: initial ? initial.target : "", keep: initial ? initial.keep : [], per: initial ? initial.per : 2,
  same_seed: initial ? initial.same_seed : true,
  // Fixed for the whole session, so a change between rounds comes from the words.
  seed: initial && initial.seed != null ? initial.seed : Math.floor(Math.random() * 1_000_000_000),
  workflow: initial ? initial.workflow || "" : "",
  picture: initial ? initial.picture : null,
});

// The reference a kept picture was described as, keyed as the server keys it.
const referenceOf = (initial: RefineRecord | null): RefineLoop["reference"] =>
  (initial && initial.picture
    ? { key: `reference:${initial.picture.file.split("/").pop()}|${initial.workflow || ""}`, items: initial.picture_items }
    : null);

// A loop the server does not have yet: a row's kept rounds, until one is run.
let localSeq = 0;
export function localLoop(label: string, slot: number | null, initial: RefineRecord | null): RefineLoop {
  return {
    id: `local-${++localSeq}`, local: true, label, slot,
    form: formOf(initial),
    rounds: initial ? initial.rounds.map((round, i) => ({ ...round, n: i + 1 })) : [],
    step: initial && initial.rounds.length ? "awaiting" : "idle",
    failure: null, auto: null, jobId: null, phase: null,
    reference: referenceOf(initial),
    stored: initial ? initial.picture : null,
    made: initial ? initial.rounds.length : 0,
    open: false, unseen: false, wantsOpen: false, changed: 0, synced: 0, stopped: false,
  };
}

// The server's loop, onto the page's object for it (kept, so the panel holding it sees the change).
export function absorb(loop: RefineLoop, server: ServerLoop): void {
  const roundsBefore = JSON.stringify(loop.rounds);
  Object.assign(loop, {
    id: server.id, local: false, label: server.label, slot: server.slot,
    rounds: server.rounds as RefineRound[], step: server.step, failure: server.failure, auto: server.auto,
    jobId: server.job_id, phase: server.phase, reference: server.reference,
    // The schema leaves the rounds' numbers optional and the picture's and the pending step's
    // fields open; they are these.
    stored: server.stored as RefinePicture | null, made: server.made, pending: server.pending as RefineLoop["pending"],
  });
  // The panel's form is the page's while it is open; the server's otherwise.
  // The schema leaves the form's picture open; it is a FormPicture.
  const serverForm = server.form as Partial<RefineForm> | undefined;
  if (!loop.open && serverForm) loop.form = { ...loop.form, ...serverForm, seed: serverForm.seed ?? loop.form.seed };
  if (!isBusy(loop)) loop.stopped = false;
  if (JSON.stringify(loop.rounds) !== roundsBefore) loop.changed += 1;
}

// What the toast says of a loop that ended with nobody watching.
export function endedText(loop: RefineLoop): string {
  const last = loop.rounds[loop.rounds.length - 1];
  const text = loop.step === "failed" && loop.failure ? t("refine stopped at {step}", { step: stepName(loop.failure.step) })
    : loop.step === "interrupted" ? t("refine was cut off; resume or discard it")
    : !last || last.unchanged || !last.proposal ? t("refine finished, nothing to change") : t("the writer has a new prompt");
  return `${loop.label}: ${text}`;
}
