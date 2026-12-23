// What was asked of the assets here, kept beside what it was asked of (in the window canvas
// 2026-12-16, row a3): while a render waits or runs, a tile for each picture it will make stands
// after its source; what it made then lands there instead of under a head of its own. It is kept
// while the page is open; loaded again, the results are under their own head as any edit's.

import { useContext, useEffect } from "../../vendor/hooks.module.js";
import { JobContext } from "../../state/progress_context.js";
import * as api from "../../lib/api.js";
import { createListeners } from "../../lib/listeners.js";
import { isInLine } from "../../state/progress_model.js";
import type { useProgress } from "../../state/progress.js";
import type { RenderLine, TrackedJob } from "../../state/progress_model.js";
import type { CompactItem } from "../../shared/imagetile.js";

// One render asked: the assets it was asked of, in order, how many pictures it makes in all, and
// the side it shows them from (picture_sides.tsx) or the move it is a clip of (picture_moves.tsx).
// `label`: what its coming card is called ("again · new seed"); none says what it is made from.
export type Ask = { id: string; sources: string[]; total: number; side?: string; move?: string; label?: string };
// A picture on its way: which asset it stands beside, the ask it is of, and how far it is.
export type Coming = { key: string; ask: string; source: string; side?: string; move?: string; label?: string; status: string; item: CompactItem };

type Held = Ask & { isSeen: boolean };

const asks = new Map<string, Held>();
// A finished render's id -> the asset it stands beside.
const landed = new Map<string, string>();
const changes = createListeners();
const changed = changes.tell;

export function noteAsk(ask: Ask): void {
  asks.set(ask.id, { ...ask, isSeen: false });
  changed();
}

// Taken back, or refused: nothing of it is coming.
export function forgetAsk(id: string): void {
  if (asks.delete(id)) changed();
}

type Track = ReturnType<typeof useProgress>;

// Puts an edit on the line and keeps it beside what it was asked of (`ask`); refused or stopped, it
// is let go, and a failure goes to `onFail`.
export function askBeside(track: Track, name: string, body: unknown, ask: Omit<Ask, "id">, onFail: (error: unknown) => void): void {
  let onLine = "";
  track(name, null, { render: { kind: "edit", body }, stage: "assets", onId: (id) => { onLine = id; noteAsk({ ...ask, id }); } })
    .catch((error) => { forgetAsk(onLine); if (!(error as { cancelled?: boolean }).cancelled) onFail(error); });
}

// Stops an ask: off the line while it waits, stopped at once while it renders. False when it
// had rendered already, so what it made is an asset as any other.
export async function stopAsk(id: string): Promise<boolean> {
  const line = await api.renders.line();
  const entry = line.entries.find((one) => one.id === id);
  if (!entry || !isInLine(entry)) return false;
  if (entry.state === "running") await api.renders.stopOne(id, true);
  else await api.renders.remove(id);
  forgetAsk(id);
  return true;
}

// An edit makes every seed of one picture, then the next picture's.
const sourceAt = ({ sources, total }: Ask, at: number): string =>
  sources[Math.min(sources.length - 1, Math.floor(at / Math.max(1, total / sources.length)))];

// Reads the line: what ended has landed, and what left the line unfinished is let go.
function follow(line: RenderLine): void {
  for (const ask of [...asks.values()]) {
    const entry = line.entries.find((one) => one.id === ask.id);
    if (entry && isInLine(entry)) { ask.isSeen = true; continue; }
    if (!entry && !ask.isSeen) continue; // asked just now: the line has not been read since
    const made = entry?.items ?? [];
    made.forEach((item, at) => { if (item.image_id) landed.set(item.image_id, sourceAt(ask, at)); });
    asks.delete(ask.id);
  }
}

// The tiles of one ask: the line's items once it runs, else as many as it will make, waiting.
function comingOf(ask: Ask, jobs: ReadonlyArray<TrackedJob>): Coming[] {
  const items = jobs.find((job) => job.id === ask.id)?.items ?? [];
  return Array.from({ length: ask.total }, (_, at) => {
    const item = items[at];
    return { key: `${ask.id}:${at}`, ask: ask.id, source: sourceAt(ask, at), side: ask.side, move: ask.move, label: ask.label, status: item?.status ?? "queued", item: (item ?? {}) as CompactItem };
  }).filter((tile) => tile.status !== "done");
}

export type Beside = { coming: Coming[]; landed: ReadonlyMap<string, string> };

export function useBeside(): Beside {
  const { line, jobs } = useContext(JobContext);
  changes.useChanges();
  useEffect(() => { if (line && asks.size) { follow(line); changed(); } }, [line]);
  return { coming: [...asks.values()].flatMap((ask) => comingOf(ask, jobs)), landed };
}

type Row = { id: string; render_id?: string | null };

// The asset a row stands beside, when it is among the rows shown; null for one in its own place.
export function sourceIn<T extends Row>(rows: ReadonlyMap<string, T>, item: T, beside: ReadonlyMap<string, string>): T | null {
  const source = item.render_id ? beside.get(item.render_id) : undefined;
  return (source && source !== item.id && rows.get(source)) || null;
}

// The rows with each one that landed moved to just after the one it was made of, in the order made.
export function standBeside<T extends Row>(shown: T[], beside: ReadonlyMap<string, string>): T[] {
  if (!beside.size) return shown;
  const rows = new Map(shown.map((item) => [item.id, item]));
  const under = new Map<string, T[]>();
  for (const item of shown) {
    const source = sourceIn(rows, item, beside);
    if (source) under.set(source.id, [...(under.get(source.id) ?? []), item]);
  }
  const withOwn = (item: T): T[] => [item, ...(under.get(item.id) ?? []).flatMap(withOwn)];
  return shown.filter((item) => !sourceIn(rows, item, beside)).flatMap(withOwn);
}
