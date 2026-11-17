// The frame sets in assets (build places rethink canvas 2026-11-17, K): the *frame sets* kind
// chip shows the game's sets under the chips, as the frame sets place drew them (its tiles,
// drawer, viewer with the versions, rename and remove), and Enter on one opens its viewer.

import type { JSX } from "preact";
import { useAnswer } from "../../lib/hooks.js";
import * as api from "../../lib/api.js";
import { FrameSetsPlace } from "./frame_sets.js";

// How many sets the game has, for the chip's count.
export function useSetCount(): number {
  const overview = useAnswer(() => api.framesets.overview(), []);
  const answer = overview.answer;
  return answer ? answer.projects.reduce((sum, project) => sum + project.sets.length, 0) : 0;
}

export type OpenedSet = { project_path: string; set: string; sheet?: string };
type SetsInAssetsProps = { game: string | null; onOpenSet?: ((opened: OpenedSet) => void) | null; onChanged?: (() => void) | null };

export function SetsInAssets({ game, onOpenSet, onChanged }: SetsInAssetsProps): JSX.Element {
  return <FrameSetsPlace inAssets game={game} version={0} onChanged={onChanged ?? (() => {})}
    onOpenSet={(opened) => onOpenSet?.(opened)} />;
}
