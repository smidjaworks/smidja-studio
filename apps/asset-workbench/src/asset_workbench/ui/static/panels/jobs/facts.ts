// What the jobs page says of a row beyond what the row builders (rows.ts) give it: its pictures so
// far (the line entry's `pictures`), what kind of work it is, where it was asked from, which line
// it is on, when it began and how long an ended one took. Read from the row and, for a render, the
// line entry it stands for (a tracked render's own, or an ended one's). Pure.

import { t } from "../../lib/i18n.js";
import { entryTab, isEffectWork, isInLine, isVoiceWork } from "../../state/progress_model.js";
import type { RenderEntry } from "../../state/progress_model.js";
import type { SavedServices } from "../../state/saved_services.js";
import type { JobRow, RowButton, RowKind } from "./rows.js";

// What a render asked again renders (TODO canvas 2026-12-19, 4), as its row says it: the pipeline
// by its title, the words, and the asset it is one more of (its picture, and the way back to it).
export type AgainLine = { pipeline: string; words: string; library: string | null };

// A row as the page lists it: the row, the buttons the page adds (a render's *open in generate →*,
// one asked again's *its picture in assets →*), for a render its entry on the line, and for one
// asked again what it renders.
export type PageRow = { row: JobRow; more: RowButton[]; entry: RenderEntry | null; again?: AgainLine | null };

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
const KIND_WORD: Record<RowKind, () => string> = {
  render: () => t("render"),
  recipe: () => t("recipe"),
  task: () => t("other work"),
};

export function kindOf(page: PageRow): string {
  const entry = entryOf(page);
  if (isEffectWork(entry)) return t("sound effects");
  return isVoiceWork(entry) ? t("voices") : KIND_WORD[page.row.kind]();
}

// The line entry a row stands for: its own (an ended render's), or its tracked job's.
export const entryOf = ({ row, entry }: PageRow): RenderEntry | null => entry ?? row.job?.entry ?? null;

// A time the server wrote, in ms.
export const stampOf = (iso: string | null | undefined): number | null => (iso ? Date.parse(iso) : null);

export const picturesOf = (page: PageRow): string[] => entryOf(page)?.pictures ?? [];

// The tab a render is filed in ("1" for one from before tabs), or null for no render and for one
// asked again of an asset under no prompt or for the voice server's.
export function tabOf(page: PageRow): string | null {
  const entry = entryOf(page);
  if (isVoiceWork(entry)) return null;
  if (page.entry || page.row.job?.render) return entry ? entryTab(entry) : "1";
  return null;
}

// Where it was asked: a render's tab in generate, the assets for one asked again there, a recipe
// run's place; what the voice server makes, the sound place.
export function fromOf(page: PageRow): string {
  const tab = tabOf(page);
  if (tab) return t("generate › tab {n}", { n: tab });
  if (entryOf(page)?.again) return t("assets");
  if (isVoiceWork(entryOf(page))) return t("sound");
  return page.row.kind === "recipe" ? t("recipes") : "";
}

// The ComfyUI a line job goes to, by name (and its address, for the pane): the host it was put in
// line for, or whichever is in use when its turn comes. One taken off the settings since says so;
// null for what is no job of the line's, and while only one host is saved.
export function hostOf(page: PageRow, { hosts, hostId }: SavedServices): { name: string; url: string } | null {
  const entry = entryOf(page);
  if (isVoiceWork(entry)) return { name: t("voice server"), url: t("this computer") };
  if (!entry || hosts.length < 2) return null;
  if (entry.host) return hosts.find((host) => host.id === entry.host) ?? { name: t("not saved any more"), url: "" };
  const inUse = hosts.find((host) => host.id === hostId);
  return inUse && isInLine(entry) ? { name: t("in use · {name}", { name: inUse.name }), url: inUse.url } : { name: t("the one in use then"), url: "" };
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
