// The frame sets in assets (build places rethink canvas 2026-11-17, K): the *frame sets* kind
// chip shows the game's sets under the chips, as the frame sets place drew them (its tiles,
// band, viewer with the versions, rename and remove), and Enter on one opens its viewer.

import type { JSX } from "preact";
import { useAnswer } from "../../lib/hooks.js";
import * as api from "../../lib/api.js";
import { FrameSetsPlace } from "./frame_sets.js";
import type { OpenedSet } from "./frame_sets_model.js";

// How many sets the game has, for the chip's count; read again as the assets change (`revision`).
export function useSetCount(revision: number): number {
  const overview = useAnswer(() => api.framesets.overview(), [revision]);
  const answer = overview.answer;
  return answer ? answer.projects.reduce((sum, project) => sum + project.sets.length, 0) : 0;
}

type SetsInAssetsProps = { game: string | null; onOpenSet?: ((opened: OpenedSet) => void) | null; onChanged?: (() => void) | null };

export function SetsInAssets({ game, onOpenSet, onChanged }: SetsInAssetsProps): JSX.Element {
  return <FrameSetsPlace game={game} onChanged={onChanged ?? (() => {})}
    onOpenSet={(opened) => onOpenSet?.(opened)} />;
}
