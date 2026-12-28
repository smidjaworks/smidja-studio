// What the render line is doing for the voices: the lines being recorded and those waiting their
// turn, and the voices being made for a character (what both sides read of it is ../work.ts).

import { useContext } from "../../../vendor/hooks.module.js";
import { JobContext } from "../../../state/progress_context.js";
import type { RenderControls } from "../../../state/progress_context.js";
import { isEffectWork, isInLine, isVoiceWork } from "../../../state/progress_model.js";
import type { RenderEntry, RenderLine } from "../../../state/progress_model.js";
import { failedOf, itemsOf, madeIn, rowsAt, stampOf } from "../work.js";
import type { RowWork } from "../work.js";

// The voices being made for a character: how many are left, the built-in speaker heard, if one is,
// and whether the job still waits its turn.
export type CastWork = { id: string; isWaiting: boolean; left: number; speaker: string | null };
export type VoiceWork = {
  // The job going on or next: a recording's, for the card over the lines.
  recording: RenderEntry | null;
  lines: ReadonlyMap<string, RowWork>;
  // The voices being made, by character.
  casting: ReadonlyMap<string, CastWork>;
  // The last job to end, when it failed and nothing was asked for since.
  failed: RenderEntry | null;
  // Changes whenever a take was made or a job ended, which is when the place is read again.
  stamp: string;
  look: RenderControls["look"];
  stop: RenderControls["abort"];
};

type CastBody = { character_id?: string; speaker?: string | null; count?: number };
const bodyOf = (entry: RenderEntry): CastBody => (entry.body ?? {}) as CastBody;

export const isCastFor = (entry: RenderEntry | null, characterId: string): boolean => entry?.kind === "cast" && bodyOf(entry).character_id === characterId;

const castOf = (entry: RenderEntry, line: RenderLine | null): CastWork => ({
  id: entry.id, isWaiting: entry.state !== "running",
  left: Math.max(0, (bodyOf(entry).count ?? 1) - madeIn(itemsOf(entry, line))), speaker: bodyOf(entry).speaker ?? null,
});

export function voiceWork(line: RenderLine | null, { look, abort }: Pick<RenderControls, "look" | "abort">): VoiceWork {
  const all = (line?.entries ?? []).filter((entry) => isVoiceWork(entry) && !isEffectWork(entry));
  const going = all.filter(isInLine);
  const recordings = going.filter((entry) => entry.kind === "record");
  return {
    recording: recordings[0] ?? null,
    lines: line ? rowsAt(recordings, line) : new Map(),
    casting: new Map(going.filter((entry) => entry.kind === "cast").map((entry) => [bodyOf(entry).character_id ?? "", castOf(entry, line)])),
    failed: failedOf(all), stamp: stampOf(all, line), look, stop: abort,
  };
}

export function useVoiceWork(): VoiceWork {
  const { line, renders } = useContext(JobContext);
  return voiceWork(line, renders);
}
