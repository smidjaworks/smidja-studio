// What the render line is doing for the voices: the lines being recorded and those waiting their
// turn, and the voices being made for a character. Read off the line the page already follows
// (state/progress_context.ts). Pure, but for the hook.

import { useContext } from "../../vendor/hooks.module.js";
import { JobContext } from "../../state/progress_context.js";
import type { RenderControls } from "../../state/progress_context.js";
import { isInLine, isVoiceWork } from "../../state/progress_model.js";
import type { RenderEntry, RenderLine } from "../../state/progress_model.js";

// Where a line is on the render line: `take` of `takes` while it is recorded.
export type LineWork = { isRecording: boolean; take: number; takes: number };
// The voices being made for a character: how many are left, and the built-in speaker heard, if one is.
export type CastWork = { left: number; speaker: string | null };
export type VoiceWork = {
  // The job going on or next: a recording's, for the card over the lines.
  recording: RenderEntry | null;
  lines: ReadonlyMap<string, LineWork>;
  // The voices being made, by character.
  casting: ReadonlyMap<string, CastWork>;
  // Changes whenever a take was made or a job ended, which is when the place is read again.
  stamp: string;
  look: RenderControls["look"];
};

type Item = NonNullable<RenderEntry["items"]>[number];

const madeIn = (items: ReadonlyArray<Item>): number => items.filter((item) => !!item.take).length;

// A job's parts as it stands: the running one's are the line's progress, fresher than its entry's.
export const itemsOf = (entry: RenderEntry, line: RenderLine | null): Item[] =>
  ((line?.running === entry.id && line.progress?.items.length ? line.progress.items as Item[] : entry.items) ?? []);

type AskedBody = { lines?: string[]; takes?: number; character_id?: string; speaker?: string | null; count?: number };
const bodyOf = (entry: RenderEntry): AskedBody => (entry.body ?? {}) as AskedBody;

const castOf = (entry: RenderEntry, line: RenderLine | null): CastWork => ({
  left: Math.max(0, (bodyOf(entry).count ?? 1) - madeIn(itemsOf(entry, line))), speaker: bodyOf(entry).speaker ?? null,
});

function linesOf(entries: RenderEntry[], line: RenderLine): Map<string, LineWork> {
  const work = new Map<string, LineWork>();
  for (const entry of entries.filter((each) => each.kind === "record")) {
    const items = itemsOf(entry, line);
    const next = entry.state === "running" ? items.find((item) => !item.take)?.line : undefined;
    for (const id of bodyOf(entry).lines ?? []) {
      const own = items.filter((item) => item.line === id);
      if (work.has(id) || (own.length > 0 && madeIn(own) === own.length)) continue;
      work.set(id, { isRecording: id === next, take: madeIn(own) + 1, takes: own.length || bodyOf(entry).takes || 1 });
    }
  }
  return work;
}

export function voiceWork(line: RenderLine | null, look: RenderControls["look"]): VoiceWork {
  const all = (line?.entries ?? []).filter(isVoiceWork);
  const going = all.filter(isInLine);
  return {
    recording: going.find((entry) => entry.kind === "record") ?? null,
    lines: line ? linesOf(going, line) : new Map(),
    casting: new Map(going.filter((entry) => entry.kind === "cast").map((entry) => [bodyOf(entry).character_id ?? "", castOf(entry, line)])),
    stamp: all.map((entry) => `${entry.id}:${entry.state}:${madeIn(itemsOf(entry, line))}`).join(),
    look,
  };
}

export function useVoiceWork(): VoiceWork {
  const { line, renders } = useContext(JobContext);
  return voiceWork(line, renders.look);
}
