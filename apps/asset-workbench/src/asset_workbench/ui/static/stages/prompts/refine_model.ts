// What the refine panel (refine_panel.tsx) and a row's refine notice (refine_parts.tsx) read of a
// refine loop: the loop's shape as state/refine.js keeps it, the steps of a round, and how the
// lines the model saw in each image of a round are merged into one table. Pure, but for the one
// hook that names the loops' types.

import { clock, stripDetail } from "../../state/progress.js";
import { useRefineLoops } from "../../state/refine.js";
import * as api from "../../lib/api.js";

export type Refine = Schema<"Refine">;
export type RefineRound = Schema<"RefineRound"> & { n: number };
type StoredPicture = NonNullable<Refine["picture"]>;
// A picture as the panel shows it: one chosen in the picker (a PictureChoice), or a stored copy's.
export type PanelPicture = { kind: string; id?: string; name: string; preview: string; detail?: string; data?: string };
// The picture a round is matched to: one chosen, or the stored copy from an earlier visit.
export type RefinePicture = PanelPicture | StoredPicture;
// The panel's fields, as the loop keeps them between visits.
export type RefineForm = {
  target: string;
  keep: string[];
  per: number;
  same_seed: boolean;
  seed: number;
  workflow: string;
  picture: RefinePicture | null;
};
// What a round asks the server: the prompt and the panel's fields.
export type RoundSettings = {
  prompt: string; target: string; picture: RefinePicture | null; keep: string[]; per: number; seed?: number;
  workflow: string | null; rules: string;
};
// A job the loop follows, as state/progress.js keeps it.
export type RefineJob = { id: string; running?: boolean; queued?: boolean; phase?: string | null; elapsed_ms?: number };
// One loop, as state/refine.js keeps it on the page.
export type RefineSession = {
  id: string;
  label: string;
  slot: number | null;
  form: RefineForm;
  rounds: RefineRound[];
  step: string;
  failure: { step: string; message: string } | null;
  auto: number | null;
  phase: string | null;
  pending?: { at?: string; ids?: string[] } | null;
  open: boolean;
  unseen: boolean;
  wantsOpen: boolean;
  changed: number;
  synced: number;
  stopped: boolean;
};
export type RefineLoops = {
  sessions: RefineSession[];
  find: (label: string, slot: number | null) => RefineSession | null;
  ensure: (label: string, slot: number | null, initial: Refine | null) => RefineSession;
  update: (session: RefineSession, patch: Partial<RefineSession>) => void;
  run: (session: RefineSession, form: RefineForm, settings: RoundSettings, rounds: number) => unknown;
  stop: (session: RefineSession) => void;
  improveAgain: (session: RefineSession, ask: { target: string; keep: string[]; rules: string }, round: RefineRound) => unknown;
  resume: (session: RefineSession) => unknown;
  discard: (session: RefineSession) => void;
  jobOf: (session: RefineSession | null) => RefineJob | null;
};

// The refine loops, typed: state/refine.js is still JS, whose context tsc reads as its empty default.
export const useLoops = (): RefineLoops => useRefineLoops() as unknown as RefineLoops;

export const COUNTS = [1, 2, 4];
export const STEPS: Array<[string, string]> = [["render", "1 · render"], ["describe", "2 · describe"], ["improve", "3 · improve the prompt"]];
// What the server says while a round's render waits for another render to finish.
export const QUEUED = "waiting for the render queue";
export const STEP_TEXT: Record<string, string> = { render: "rendering", describe: "describing the renders", improve: "improving the prompt" };
export const stepIndex = (step: string): number => STEPS.findIndex(([id]) => id === step);

// Which image of how many, the sampler's step and the time so far, so a render of minutes does not look stuck.
export const progressOf = (job: RefineJob | null): string => {
  if (!job || !job.running) return "";
  const { detail } = stripDetail(job, 0);
  return [detail, job.elapsed_ms ? clock(job.elapsed_ms) : ""].filter(Boolean).map((part) => " · " + part).join("");
};

// The labels the writer still judged wrong in a round, for the header.
export const stillOff = (round: RefineRound): string[] =>
  round.lines.filter((line) => line.verdict === "differs").map((line) => line.label);

export const verdictOf = (lines: RefineRound["lines"], label: string): string | null => {
  const found = lines.find((line) => line.label.toLowerCase() === label.toLowerCase());
  return found ? found.verdict : null;
};

// A label's line across a round's images: what each said, whether they agree, and whether all said it.
export type SeenRow = { label: string; said: Array<{ at: number; text: string }>; agree: boolean; everywhere: boolean };

const normal = (text: string): string => text.toLowerCase().replace(/\s+/g, " ").trim();

// The lines of every image in a round, one row per label: where the images say the same, the
// line is shown once; where they disagree, the row lists what each one said.
export function mergeSeen(seen: RefineRound["seen"]): SeenRow[] {
  const rows: Array<Pick<SeenRow, "label" | "said">> = [];
  seen.forEach((items, at) => items.forEach(({ label, text }) => {
    let row = rows.find((r) => r.label.toLowerCase() === label.toLowerCase());
    if (!row) rows.push(row = { label, said: [] });
    row.said.push({ at, text });
  }));
  return rows.map((row) => ({
    ...row,
    agree: row.said.every((said) => normal(said.text) === normal(row.said[0].text)),
    everywhere: row.said.length === seen.length,
  }));
}

// Which images a line came from, said the short way.
export const whereSaid = (row: SeenRow, total: number): string => {
  if (total === 1) return "";
  if (!row.agree) return "they differ";
  if (row.everywhere) return total === 2 ? "both" : `all ${total}`;
  return row.said.length === 1 ? `image ${row.said[0].at + 1} only` : `images ${row.said.map((said) => said.at + 1).join(", ")}`;
};

// The stored copy of a picture, as a choice the describe step understands.
export const storedPicture = (picture: StoredPicture): PanelPicture => {
  const id = picture.file.split("/").pop();
  return { kind: "reference", id, name: picture.name, preview: api.prompts.referenceUrl(picture.file, 160) };
};

// The picture a form starts with, as a choice: one chosen before, else the stored copy's.
export const pictureChoice = (picture: RefinePicture | null): PanelPicture | null =>
  picture ? ("kind" in picture ? picture : storedPicture(picture)) : null;
