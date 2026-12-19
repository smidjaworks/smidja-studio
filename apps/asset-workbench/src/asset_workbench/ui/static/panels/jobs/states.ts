// The jobs page's five states (TODO canvas 2026-12-19, JG): what its count tiles say and filter by,
// and the word and dot of a row's *state* column. A row's state is read from where it is listed
// and its tone (rows.ts): running (on a line or here), waiting its turn, needs you (parked, held,
// or ended with something to look at), failed, done. An ended render (ended_rows.ts) is done,
// failed, or done all the same when it was stopped.

import { t } from "../../lib/i18n.js";
import type { StatTile } from "../../ui/stat_tiles.js";
import type { JobRow } from "./rows.js";

export type JobsState = "running" | "waiting" | "you" | "failed" | "done";
export const STATES: JobsState[] = ["running", "waiting", "you", "failed", "done"];

// Each state's word on a row; the tiles of the ended ones say *today*.
export const STATE_WORDS: Record<JobsState, () => string> = {
  running: () => t("running"),
  waiting: () => t("waiting"),
  you: () => t("needs you"),
  failed: () => t("failed"),
  done: () => t("done"),
};

const TILE_WORDS: Record<JobsState, () => string> = {
  ...STATE_WORDS,
  failed: () => t("failed today"),
  done: () => t("done today"),
};

// An ended render's row (ended_rows.ts) stands for a line entry, never for a tracked job.
export const isEndedRow = (row: JobRow): boolean => row.key.startsWith("ended:");

export function stateOf(row: JobRow): JobsState {
  if (row.group === "running" || row.group === "here") return "running";
  // A render a restart cut off is listed on the line, held: it waits for *resume*, not its turn.
  if (row.group === "waiting") return row.tone === "held" ? "you" : "waiting";
  if (row.tone === "bad") return "failed";
  return row.tone === "ready" || isEndedRow(row) ? "done" : "you";
}

// The five tiles with their counts, of `rows`: what runs, waits and needs you now, and what ended today.
export function stateTiles(rows: ReadonlyArray<JobRow>): StatTile<JobsState>[] {
  return STATES.map((state) => ({
    id: state, tone: state, label: TILE_WORDS[state](),
    count: rows.filter((row) => stateOf(row) === state).length,
  }));
}
