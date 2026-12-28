// What the render line is doing for the sound place, either side of it: the lines a recording is of,
// or the sounds being made, each being made or waiting its turn. Read off the line the page already
// follows (state/progress_context.ts). Pure.

import { isInLine } from "../../state/progress_model.js";
import type { RenderEntry, RenderLine } from "../../state/progress_model.js";

// Where a row is on the render line: `take` of `takes` while it is made.
export type RowWork = { isGoing: boolean; take: number; takes: number };
export type Item = NonNullable<RenderEntry["items"]>[number];

export const madeIn = (items: ReadonlyArray<Item>): number => items.filter((item) => !!item.take).length;
// Still to be made: not made, and neither failed nor passed over.
export const isToCome = (item: Item): boolean => item.status === "queued" || item.status === "running";

// A job's parts as it stands: the running one's are the line's progress, fresher than its entry's.
export const itemsOf = (entry: RenderEntry, line: RenderLine | null): Item[] =>
  ((line?.running === entry.id && line.progress?.items.length ? line.progress.items as Item[] : entry.items) ?? []);

// The rows a job was asked for by their ids: a recording's lines, or the sounds. A part of either
// names its row as its `line`.
type AskedBody = { lines?: string[]; sounds?: string[]; takes?: number };
const askedOf = (entry: RenderEntry): { ids: string[]; takes: number } => {
  const { lines, sounds, takes = 1 } = (entry.body ?? {}) as AskedBody;
  return { ids: lines ?? sounds ?? [], takes };
};

// How many rows a job is of: its parts' once it began, before that what was asked.
export const rowsIn = (entry: RenderEntry, items: ReadonlyArray<Item>): number =>
  (items.length ? new Set(items.map((item) => item.line)).size : askedOf(entry).ids.length);

// Each row the jobs `entries` are of, where it is at.
export function rowsAt(entries: ReadonlyArray<RenderEntry>, line: RenderLine): Map<string, RowWork> {
  const work = new Map<string, RowWork>();
  for (const entry of entries) {
    const { ids, takes } = askedOf(entry);
    const items = itemsOf(entry, line);
    const next = entry.state === "running" && !line.paused ? items.find(isToCome)?.line : undefined;
    for (const id of ids) {
      const own = items.filter((item) => item.line === id);
      // A job that began has parts for each row it still makes; one with none was done before.
      if (work.has(id) || (items.length > 0 && !own.some(isToCome))) continue;
      work.set(id, { isGoing: id === next, take: madeIn(own) + 1, takes: own.length || takes });
    }
  }
  return work;
}

// The last of these jobs to end, when it failed and none is going on since.
export function failedOf(all: ReadonlyArray<RenderEntry>): RenderEntry | null {
  const ended = all.filter((entry) => !isInLine(entry) && !!entry.ended_at).sort((one, other) => (one.ended_at ?? "").localeCompare(other.ended_at ?? ""));
  const last = ended.at(-1);
  return last?.state === "failed" && !all.some(isInLine) ? last : null;
}

// Changes whenever a take was made or a job ended, which is when the side is read again.
export const stampOf = (all: ReadonlyArray<RenderEntry>, line: RenderLine | null): string =>
  all.map((entry) => `${entry.id}:${entry.state}:${madeIn(itemsOf(entry, line))}`).join();
