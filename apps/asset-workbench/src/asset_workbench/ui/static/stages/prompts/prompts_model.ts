// What the prompts step (prompts.tsx) holds and works out without asking anyone: a row of the
// batch with the page's own marks on it, what of a row is saved, where a row stands, and the
// words of the writer's button and menu. Pure.

import { joined } from "../../lib/format.js";
import { t, tn } from "../../lib/i18n.js";
import { renderStateOf } from "../../shared/row_render.js";
import type { RowRenderState } from "../../shared/row_render.js";

export type Refine = Schema<"Refine">;
export type ClipSource = Schema<"ClipSource">;
export type SourcePicture = Schema<"SourcePicture">;
export type Written = Schema<"WrittenBatch">;

// The fields a prompt is saved with. Tags are left out: they belong to the prompt library.
// `yours` marks a prompt written by hand. `refine` is what its refine panel kept (settings and
// rounds), which travels with the prompt. `source` is the render a clip prompt starts from.
// `lyrics` are what a song's caption is sung with (prompt_song.tsx).
type PlainPrompt = {
  label: string;
  prompt: string;
  lyrics?: string;
  axes: string[];
  yours?: boolean;
  refine?: Refine;
  source?: ClipSource;
  from_library?: string;
};

// A row of the batch: the saved prompt, its number and tags, and what the page marks on it
// (culled, being edited or rewritten, new, the text it had before), none of which is sent.
export type BatchRow = PlainPrompt & {
  index?: number;
  tags?: string[];
  rid?: string; // a stable id for the page's own bookkeeping
  uid?: string; // the tag a rewrite finds its row by again
  culled?: boolean;
  editing?: boolean;
  before?: { label: string; prompt: string; lyrics?: string; tags?: string[] };
  regen?: boolean;
  regenMode?: string;
  nudge?: string;
  rewriting?: boolean;
  rewritten?: boolean;
  fresh?: boolean;
  origin?: string; // a row from the assets: where it came from (`seed 0 · made by flux · text to image`)
  old?: PlainPrompt & { tags?: string[] };
};

// A run of the writer that stopped part-way, and how many it was asked for.
export type Incomplete = NonNullable<Written["incomplete"]> & { wanted: number };
// What one undo puts back: the rows before a replace or a style added to all.
export type Undo = { rows: BatchRow[]; sync: boolean; message: string };
// What the writer's line was before "from an image" or "write variations", for one undo.
export type DescribeUndo = { anchor: string; rules: string; reference: SourcePicture | null; fromPrompt: string | null };
// What generate does once a batch exists.
export type WriteMode = "add" | "refill" | "replace";
export type SongMode = "idea" | "lyrics" | "instrumental";

export const plain = ({ label, prompt, lyrics, axes, yours, refine, source, from_library }: PlainPrompt): PlainPrompt =>
  ({ label, prompt, lyrics: lyrics || undefined, axes, yours, refine, source, from_library });
export const folded = (text: string | null | undefined): string => (text || "").toLowerCase().replace(/\s+/g, " ").trim();
export const tagsOf = (row: { tags?: string[] }): string[] => row.tags || [];
// What is sent: the rows kept, without the page's marks.
export const keptPlain = (rows: ReadonlyArray<BatchRow>): PlainPrompt[] => rows.filter((row) => !row.culled).map(plain);
// The kept rows and the picture they were made from, as one string to compare.
export const snapshot = (rows: ReadonlyArray<BatchRow>, picture: SourcePicture | null | undefined): string =>
  JSON.stringify([keptPlain(rows), picture || null]);
// Rows are keyed by their index, and removing one leaves a gap, so a new one takes the next
// number above the highest rather than the row count. A row put back by "keep old" has no index
// of its own, which makes this NaN, as it always has (hence the cast).
export const nextIndex = (rows: ReadonlyArray<BatchRow>): number => Math.max(-1, ...rows.map((row) => row.index as number)) + 1;
export const marked = (written: ReadonlyArray<BatchRow>): BatchRow[] => written.map((row) => ({ ...row, fresh: true }));
// The rows a run of the writer added: the last `added` of what it answers.
export const writtenOf = (answer: Written): BatchRow[] => answer.prompts.slice(answer.prompts.length - answer.added);
// A row rewritten: the old text kept for "keep old".
export const oldOf = (row: BatchRow): BatchRow["old"] => ({ ...plain(row), tags: row.tags });

// `prompt` with a style's line added after it, as one more clause.
export function withStyle(prompt: string, line: string): string {
  const text = prompt.trim();
  if (text.toLowerCase().includes(line.trim().toLowerCase())) return prompt;
  return text ? `${text.replace(/[\s,.;]+$/, "")}, ${line.trim()}` : line.trim();
}

// Where a row stands, for the state column: culled, kept (a render of it was kept in assets),
// rendered (or edited since), being rewritten, new, yours, from saved prompts; null for none.
export function rowState(row: BatchRow, rr: RowRenderState, at: number, isKept: boolean): [string | null, string] {
  if (row.culled) return ["culled", t("culled")];
  if (row.rewriting) return ["busy", t("rewriting…")];
  if (isKept) return ["kept", t("kept")];
  const rendered = renderStateOf(rr, at);
  if (rendered === "current") return ["rendered", t("rendered")];
  if (rendered === "edited") return ["edited", t("edited")];
  if (row.fresh) return ["new", row.rewritten ? t("rewritten") : t("new")];
  if (row.yours) return ["yours", t("yours")];
  if (row.from_library) return ["saved", t("saved")];
  return [null, ""];
}

// With nothing yet, or nothing culled to refill, the choice falls back to what makes sense:
// a first batch is a plain generate.
export function effectiveMode(mode: WriteMode, rows: ReadonlyArray<BatchRow>, isFromPictures: boolean): WriteMode {
  const culled = rows.filter((row) => row.culled).length;
  if (rows.length === 0) return "replace";
  return mode === "refill" && (!culled || isFromPictures) ? "add" : mode;
}

type WriteWords = { isWriting: boolean; isFromPictures: boolean; effective: WriteMode; rows: number; clips: number; toWrite: number };

// The writer's button: what pressing it does now.
export function writeLabel({ isWriting, isFromPictures, effective, rows, clips, toWrite }: WriteWords): string {
  if (isWriting) return t("writing…");
  if (isFromPictures) {
    return effective === "replace" && rows ? t("replace all {n}", { n: rows }) : tn(clips, "write {n} clip prompt", "write {n} clip prompts");
  }
  if (effective === "refill") return t("refill {n} culled", { n: toWrite });
  if (effective === "replace") return rows ? t("replace all {n}", { n: rows }) : t("write {n}", { n: toWrite });
  return t("add {n}", { n: toWrite });
}

type WriteItemsInput = Omit<WriteWords, "isWriting" | "clips"> & { culled: number; yours: number; isClips: boolean };

// The writer's menu: add, refill the culled, replace all, each saying what it does to this batch.
export function writeItems({ isFromPictures, effective, rows, toWrite, culled, yours, isClips }: WriteItemsInput): MenuItem[] {
  return [
    { id: "add", label: t("add"), on: effective === "add", disabled: rows === 0,
      desc: isClips && isFromPictures
        ? t("adds the clip prompts after the {n} you have", { n: rows })
        : t("writes {count} new after the {n} you have", { count: toWrite, n: rows }) },
    ...(isFromPictures ? [] : [{ id: "refill", label: t("refill culled · {n}", { n: culled }), on: effective === "refill",
      disabled: !culled,
      desc: culled ? t("rewrites only the {n} culled; the rest stay", { n: culled }) : t("cull a prompt first") }]),
    { id: "replace", label: t("replace all"), on: effective === "replace" && rows > 0, danger: true, disabled: rows === 0,
      desc: yours
        ? t("throws away all {n}, including your {yours} own, and writes a fresh batch; you can undo it", { n: rows, yours })
        : t("throws away all {n} and writes a fresh batch; you can undo it", { n: rows }) },
  ];
}

// The cue over the writer's field: what to write about, for the target and the pipeline.
export function ideaLabel(isMusic: boolean, song: SongMode, kind: string | null, needsPicture: boolean): string {
  if (isMusic && song === "lyrics") return t("your lyrics (and a line on the style, if you like)");
  if (isMusic) return t("the song: what it is for, its mood, its voice");
  if (kind === "video" && !needsPicture) return t("the subject and what happens (no picture to start from)");
  return t("write about");
}

export const axesOf = (axes: string): string[] => axes.split(",").map((axis) => axis.trim()).filter(Boolean);

// The rules-and-axes fold's one line.
export const foldSummary = (rules: string, axes: ReadonlyArray<string>): string => joined(
  rules.trim() && t("rules: {rules}", { rules: rules.trim().split("\n")[0] }),
  axes.length && t("axes: {axes}", { axes: axes.join(", ") }),
) || t("none");

// The describe preset a question is saved over; null makes a new one. One of your own keeps its place when the
// question was corrected under the name it has, or when only the name is new.
export function savedOver(preset: Schema<"DescribePreset"> | null, name: string, question: string): string | null {
  if (!preset || preset.builtin) return null;
  return preset.name === name || preset.text === question ? preset.id : null;
}
