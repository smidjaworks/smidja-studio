// What the jobs page says of a row beyond what the row builders (rows.ts) give it: its pictures so
// far (the line entry's `pictures`), what kind of work it is, where it was asked from, which line
// it is on, when it began and how long an ended one took. Read from the row and, for a render, the
// line entry it stands for (a tracked render's own, or an ended one's). Pure.

import { t } from "../../lib/i18n.js";
import type { RenderEntry } from "../../state/progress_model.js";
import type { JobRow, RowButton, RowKind } from "./rows.js";

// A row as the page lists it: the row, the buttons the page adds (a render's *open in generate →*)
// and, for a render, its entry on the line.
export type PageRow = { row: JobRow; more: RowButton[]; entry: RenderEntry | null };

// The lines the table is grouped by, in their order: a row's kind is the line it is on; what
// ended is a group of its own.
export type LineId = RowKind | "ended";
export const LINES: LineId[] = ["render", "recipe", "task", "ended"];
export const LINE_WORDS: Record<LineId, () => string> = {
  render: () => t("render line"),
  recipe: () => t("recipes line"),
  task: () => t("other work"),
  ended: () => t("ended"),
};

// One job's kind, as its *kind* column says it.
export const KIND_WORD: Record<RowKind, () => string> = {
  render: () => t("render"),
  recipe: () => t("recipe"),
  task: () => t("other work"),
};

const entryOf = ({ row, entry }: PageRow): RenderEntry | null => entry ?? row.job?.entry ?? null;
const stampOf = (iso: string | null | undefined): number | null => (iso ? Date.parse(iso) : null);

export const picturesOf = (page: PageRow): string[] => entryOf(page)?.pictures ?? [];

// The tab a render was asked in ("1" for one from before tabs), or null for no render.
export function tabOf({ row, entry }: PageRow): string | null {
  if (entry) return entry.tab ?? "1";
  return row.job?.render ? row.job.entry?.tab ?? "1" : null;
}

// Where it was asked: a render's tab in generate, a recipe run's place.
export function fromOf(page: PageRow): string {
  const tab = tabOf(page);
  if (tab) return t("generate › tab {n}", { n: tab });
  return page.row.kind === "recipe" ? t("recipes") : "";
}

// When it began, in ms: counted here, or as its line entry says (asked, while it has not started).
export function beganOf(page: PageRow): number | null {
  const entry = entryOf(page);
  return page.row.since ?? stampOf(entry?.started_at) ?? stampOf(entry?.asked_at);
}

// How long an ended render took, in ms; null for any other row (its time is its own).
export function tookOf({ entry }: PageRow): number | null {
  const began = stampOf(entry?.started_at);
  const ended = stampOf(entry?.ended_at);
  return began !== null && ended !== null ? Math.max(0, ended - began) : null;
}
