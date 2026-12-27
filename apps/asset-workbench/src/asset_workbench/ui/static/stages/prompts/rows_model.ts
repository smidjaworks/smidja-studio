// How the prompts step's rows change (prompts.tsx): each edit as a function from the rows before
// to the rows after, so the step's handlers are one `setRows` each and a test can read them. Pure.

import { nextIndex, oldOf, plain, withStyle } from "./prompts_model.js";
import type { BatchRow, Refine } from "./prompts_model.js";
import type { PromptOffer } from "../../state/prompt_offer.js";
import { t } from "../../lib/i18n.js";

type Rows = ReadonlyArray<BatchRow>;

export const updateAt = (rows: Rows, at: number, change: (row: BatchRow) => BatchRow): BatchRow[] =>
  rows.map((row, i) => (i === at ? change(row) : row));
export const renumbered = (rows: Rows): BatchRow[] => rows.map((row, i) => ({ ...row, index: i }));

// The rows as read from the server, a prompt offered from the details view after them, then
// any the person added before the list arrived (the step opens with none), numbered on.
export function loadedRows(held: Rows, early: Rows): BatchRow[] {
  const next = nextIndex(held);
  return [...held, ...early.map((row, k) => ({ ...row, index: next + k }))];
}

// The rows handed to the step (state/prompt_offer.ts), added after what is there, fresh; a
// variant's keeps its picture as the row's source, one from the assets says where it came from.
export function withOffer(prompts: Rows, offers: ReadonlyArray<PromptOffer>): BatchRow[] {
  const first = nextIndex(prompts);
  return [...prompts, ...offers.map((offer, k) => ({
    index: first + k, label: offer.label, prompt: offer.prompt, axes: [], tags: [], yours: true, fresh: true,
    ...(offer.lyrics ? { lyrics: offer.lyrics } : {}), ...(offer.source ? { source: offer.source } : {}),
    ...(offer.origin ? { origin: offer.origin.line } : {}) }))];
}

// The rows' order with the ones removed still in it: `order` as it was held, and any row it does
// not name where it stands now. A removed one stays after the row it came after.
export function orderWith(order: ReadonlyArray<string>, rows: Rows): string[] {
  const all = rows.flatMap((row) => row.rid ?? []);
  order.forEach((rid, i) => { if (!all.includes(rid)) all.splice(i ? all.indexOf(order[i - 1]) + 1 : 0, 0, rid); });
  return all;
}

// A removed row back at its place, before the first row still there that came after it; the
// others stay as they are now. One that is there already (another undo brought it) is left alone.
export function putBack(rows: Rows, order: ReadonlyArray<string>, removed: BatchRow): BatchRow[] {
  if (rows.some((row) => row.rid === removed.rid)) return [...rows];
  const all = orderWith(order, rows);
  const later = new Set(all.slice(all.indexOf(removed.rid as string) + 1)); // only a row with its rid is removed with an undo
  const at = rows.findIndex((row) => !!row.rid && later.has(row.rid));
  const row = { ...removed, editing: false, before: undefined, rewriting: false };
  return at < 0 ? [...rows, row] : [...rows.slice(0, at), row, ...rows.slice(at)];
}

// Editing in place: what the row was is kept, so Escape leaves it as it was; one row at a time.
export const startEditing = (rows: Rows, at: number): BatchRow[] => rows.map((row, i) => (i === at
  ? { ...row, editing: true, before: { label: row.label, prompt: row.prompt, lyrics: row.lyrics, tags: row.tags } }
  : row.editing ? { ...row, editing: false, before: undefined } : row));

export const leftEditing = (rows: Rows, at: number, keepIt: boolean): BatchRow[] => updateAt(rows, at, (row) =>
  keepIt || !row.before ? { ...row, editing: false, before: undefined } : { ...row, ...row.before, editing: false, before: undefined });

// A prompt chosen in the refine panel goes in as a rewrite does, so "keep old" brings the old one back.
export const withRefined = (rows: Rows, at: number, text: string, refine: Refine): BatchRow[] => updateAt(rows, at, (row) =>
  row.prompt === text ? { ...row, refine } : { ...row, prompt: text, refine, fresh: true, rewritten: true, old: oldOf(row) });

// An edit made by talking to the writer goes in the same way.
export const withEdited = (rows: Rows, at: number, text: string): BatchRow[] => updateAt(rows, at, (row) =>
  ({ ...row, prompt: text, regen: false, fresh: true, rewritten: true, old: oldOf(row) }));

export const withOld = (rows: Rows, at: number): BatchRow[] => updateAt(rows, at, (row) => ({ ...row.old, rid: row.rid } as BatchRow)); // a rewritten row always has its old one

// Added after what is there. A missing label takes the next "Variation N", as the writer's do.
export function withOwn(rows: Rows, items: ReadonlyArray<{ label?: string; prompt: string; axes?: string[] }>, tags: ReadonlyArray<string> = []): BatchRow[] {
  const first = nextIndex(rows);
  return [...rows, ...items.map(({ label, prompt, axes }, k) => ({
    index: first + k, label: label || t("Variation {n}", { n: rows.length + k + 1 }), prompt, axes: axes || [], tags: [...tags], yours: true, fresh: true,
  }))];
}

// A saved prompt from the library, after the batch.
export const withSaved = (rows: Rows, entry: Schema<"LibraryPrompt">): BatchRow[] => [...rows, {
  index: nextIndex(rows), label: entry.label || t("From saved prompts"),
  prompt: entry.prompt, lyrics: entry.lyrics, axes: [], tags: entry.tags || [], from_library: entry.id, fresh: true,
}];

// Another picture for one clip prompt; its words stay, and say what the old picture was until rewritten.
export const withPicture = (rows: Rows, at: number, id: string, prompt: string, label: string | undefined): BatchRow[] =>
  updateAt(rows, at, (row) => ({ ...row, source: { render_id: id, prompt, ...(label ? { label } : {}) } }));

// A row being rewritten, found again by `uid` when the new text arrives.
export const markRewriting = (rows: Rows, at: number, uid: string): BatchRow[] =>
  updateAt(rows, at, (row) => ({ ...row, uid, regen: false, editing: false, rewriting: true }));

// The rewritten row in place of the one tagged `uid`, or that row back as it was when nothing came.
// It is still that row to the page (its `rid`): selected, and in its place among the ones removed.
export function placeRewrite(rows: Rows, uid: string, written: ReadonlyArray<BatchRow>, from: BatchRow): BatchRow[] {
  return rows.map((row) => (row.uid !== uid ? row : written.length
    ? { ...written[0], rid: row.rid, source: from.source, from_library: from.from_library, fresh: true, rewritten: true, old: { ...plain(from), tags: from.tags }, tags: from.tags }
    : { ...row, regen: false, editing: false, rewriting: false }));
}

// A clip prompt rewritten from its picture keeps its label.
export function placeClipRewrite(rows: Rows, uid: string, written: ReadonlyArray<BatchRow>): BatchRow[] {
  return rows.map((row) => (row.uid !== uid ? row : written.length
    ? { ...written[0], rid: row.rid, label: row.label, from_library: row.from_library, fresh: true, rewritten: true, old: oldOf(row), tags: row.tags }
    : { ...row, rewriting: false }));
}

// Every prompt not culled gets the style's line after it; one that already says it is left alone.
export const withStyleOnAll = (rows: Rows, line: string): BatchRow[] =>
  rows.map((row) => (row.culled ? row : { ...row, prompt: withStyle(row.prompt, line) }));

// The rows as they are now, after a save of `sent` was answered with `saved` (the kept ones, in
// order). Those sent as culled go; each saved one takes the server's fields, unless it was edited
// while the save was on its way. The page's marks (an open editor, a rewrite) stay.
export function resynced(now: Rows, sent: Rows, saved: Rows): BatchRow[] {
  const gone = new Set(sent.filter((row) => row.culled).map((row) => row.rid));
  const answers = new Map(sent.filter((row) => !row.culled).map((row, i) => [row.rid, { sent: row, saved: saved[i] }]));
  return now.filter((row) => !(row.culled && gone.has(row.rid))).map((row) => {
    const answer = row.rid ? answers.get(row.rid) : undefined;
    if (!answer?.saved || JSON.stringify(plain(row)) !== JSON.stringify(plain(answer.sent))) return row;
    return { ...row, ...plain(answer.saved) };
  });
}
