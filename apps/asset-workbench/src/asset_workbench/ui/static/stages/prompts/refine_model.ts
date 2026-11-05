// What the refine panel (refine_panel.tsx) and a row's refine notice (refine_parts.tsx) read of a
// refine loop: the loop's shape as state/refine.tsx keeps it, the steps of a round, and how the
// lines the model saw in each image of a round are merged into one table. Pure, but for the one
// hook that names the loops' types.

import { clock, stripDetail } from "../../state/progress.js";
import type { TrackedJob } from "../../state/progress.js";
import { useRefineLoops } from "../../state/refine.js";
import type { ChosenPicture, FormPicture, RefineForm, RefineLoop, RefineLoops, RefineRound, RoundSettings } from "../../state/refine.js";
import * as api from "../../lib/api.js";
import { t, tw, w } from "../../lib/i18n.js";

export type Refine = Schema<"Refine">;
export type { RefineRound };
type StoredPicture = NonNullable<Refine["picture"]>;
// A picture as the panel shows it: one chosen in the picker (a PictureChoice), or a stored copy's.
export type PanelPicture = ChosenPicture;
// The picture a round is matched to: one chosen, or the stored copy from an earlier visit.
export type RefinePicture = FormPicture;
// What a round asks the server (the prompt and the panel's fields), and the panel's fields.
export type { RefineForm, RoundSettings };
// A job the loop follows, and one loop, as state/progress.tsx and state/refine.tsx keep them.
export type RefineJob = TrackedJob;
export type RefineSession = RefineLoop;
export type { RefineLoops };

export const useLoops = (): RefineLoops => useRefineLoops();

export const COUNTS = [1, 2, 4];
// The steps' names and what each is doing, marked words drawn with tw().
export const STEPS: Array<[string, string]> = [["render", w("1 · render")], ["describe", w("2 · describe")], ["improve", w("3 · improve the prompt")]];
// What the server says while a round's render waits for another render to finish (compared, not shown).
export const QUEUED = "waiting for the render queue";
export const STEP_TEXT: Record<string, string> = { render: w("rendering"), describe: w("describing the renders"), improve: w("improving the prompt") };
// What a step is doing, in the page's language.
export const stepText = (step: string): string => tw(STEP_TEXT[step] ?? step);
const STEP_NAME: Record<string, string> = { render: w("render"), describe: w("describe"), improve: w("improve") };
// A step's name, as a failure says where it stopped.
export const stepName = (step: string): string => tw(STEP_NAME[step] ?? step);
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
  if (!row.agree) return t("they differ");
  if (row.everywhere) return total === 2 ? t("both") : t("all {n}", { n: total });
  return row.said.length === 1 ? t("image {n} only", { n: row.said[0].at + 1 }) : t("images {list}", { list: row.said.map((said) => said.at + 1).join(", ") });
};

// The stored copy of a picture, as a choice the describe step understands.
export const storedPicture = (picture: StoredPicture): PanelPicture => {
  const id = picture.file.split("/").pop();
  return { kind: "reference", id, name: picture.name, preview: api.prompts.referenceUrl(picture.file, 160) };
};

// The picture a form starts with, as a choice: one chosen before, else the stored copy's.
export const pictureChoice = (picture: RefinePicture | null): PanelPicture | null =>
  picture ? ("kind" in picture ? picture : storedPicture(picture)) : null;
