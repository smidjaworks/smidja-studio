// What the render line is doing for the voices: the lines being recorded and those waiting their
// turn, and the voices being made for a character. Read off the line the page already follows
// (state/progress_context.ts). Pure, but for the hook.

import { useContext } from "../../../vendor/hooks.module.js";
import { JobContext } from "../../../state/progress_context.js";
import type { RenderControls } from "../../../state/progress_context.js";
import { isInLine, isVoiceWork } from "../../../state/progress_model.js";
import type { RenderEntry, RenderLine } from "../../../state/progress_model.js";

// Where a line is on the render line: `take` of `takes` while it is recorded.
export type LineWork = { isRecording: boolean; take: number; takes: number };
// The voices being made for a character: how many are left, the built-in speaker heard, if one is,
// and whether the job still waits its turn.
export type CastWork = { id: string; isWaiting: boolean; left: number; speaker: string | null };
export type VoiceWork = {
  // The job going on or next: a recording's, for the card over the lines.
  recording: RenderEntry | null;
  lines: ReadonlyMap<string, LineWork>;
  // The voices being made, by character.
  casting: ReadonlyMap<string, CastWork>;
  // The last job to end, when it failed and nothing was asked for since.
  failed: RenderEntry | null;
  // Changes whenever a take was made or a job ended, which is when the place is read again.
  stamp: string;
  look: RenderControls["look"];
  stop: RenderControls["abort"];
};

type Item = NonNullable<RenderEntry["items"]>[number];

const madeIn = (items: ReadonlyArray<Item>): number => items.filter((item) => !!item.take).length;
// Still to be made: not made, and neither failed nor passed over.
export const isToCome = (item: Item): boolean => item.status === "queued" || item.status === "running";

// A job's parts as it stands: the running one's are the line's progress, fresher than its entry's.
export const itemsOf = (entry: RenderEntry, line: RenderLine | null): Item[] =>
  ((line?.running === entry.id && line.progress?.items.length ? line.progress.items as Item[] : entry.items) ?? []);

type AskedBody = { lines?: string[]; takes?: number; character_id?: string; speaker?: string | null; count?: number };
const bodyOf = (entry: RenderEntry): AskedBody => (entry.body ?? {}) as AskedBody;

// How many lines a recording is of: its parts once it began, before that what was asked.
export const linesIn = (entry: RenderEntry, items: ReadonlyArray<Item>): number =>
  (items.length ? new Set(items.map((item) => item.line)).size : bodyOf(entry).lines?.length ?? 0);

export const isCastFor = (entry: RenderEntry | null, characterId: string): boolean => entry?.kind === "cast" && bodyOf(entry).character_id === characterId;

const castOf = (entry: RenderEntry, line: RenderLine | null): CastWork => ({
  id: entry.id, isWaiting: entry.state !== "running",
  left: Math.max(0, (bodyOf(entry).count ?? 1) - madeIn(itemsOf(entry, line))), speaker: bodyOf(entry).speaker ?? null,
});

function linesOf(entries: RenderEntry[], line: RenderLine): Map<string, LineWork> {
  const work = new Map<string, LineWork>();
  for (const entry of entries.filter((each) => each.kind === "record")) {
    const items = itemsOf(entry, line);
    const next = entry.state === "running" && !line.paused ? items.find(isToCome)?.line : undefined;
    for (const id of bodyOf(entry).lines ?? []) {
      const own = items.filter((item) => item.line === id);
      // A job that began has parts for each line it still records; one with none was done before.
      if (work.has(id) || (items.length > 0 && !own.some(isToCome))) continue;
      work.set(id, { isRecording: id === next, take: madeIn(own) + 1, takes: own.length || bodyOf(entry).takes || 1 });
    }
  }
  return work;
}

function failedOf(all: RenderEntry[], going: RenderEntry[]): RenderEntry | null {
  const ended = all.filter((entry) => !isInLine(entry) && !!entry.ended_at).sort((one, other) => (one.ended_at ?? "").localeCompare(other.ended_at ?? ""));
  const last = ended.at(-1);
  return last?.state === "failed" && !going.length ? last : null;
}

export function voiceWork(line: RenderLine | null, { look, abort }: Pick<RenderControls, "look" | "abort">): VoiceWork {
  const all = (line?.entries ?? []).filter(isVoiceWork);
  const going = all.filter(isInLine);
  return {
    recording: going.find((entry) => entry.kind === "record") ?? null,
    lines: line ? linesOf(going, line) : new Map(),
    casting: new Map(going.filter((entry) => entry.kind === "cast").map((entry) => [bodyOf(entry).character_id ?? "", castOf(entry, line)])),
    failed: failedOf(all, going),
    stamp: all.map((entry) => `${entry.id}:${entry.state}:${madeIn(itemsOf(entry, line))}`).join(),
    look, stop: abort,
  };
}

export function useVoiceWork(): VoiceWork {
  const { line, renders } = useContext(JobContext);
  return voiceWork(line, renders);
}
