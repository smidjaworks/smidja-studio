// Writing make moves' clips for MiniMax H3 (TODO canvas 2026-11-16, MA): the writer is told what
// the picture shows (the character's words, else its prompt, the catalog's description or its
// name, and the way it faces), how the move goes and the ticks left on, and answers H3's three-part
// document (POST /prompts/motion). The answer is what is sent for the move, as it is: nothing is
// put round it (moves_model.ts's sentOf). A clip pipeline writes for the prompt model its kind
// names (media.json: a video pipeline's is h3), so the writer is offered only when that is H3.

import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { targetModelOf } from "../../lib/media.js";
import { stillText, viewOf } from "../../shared/views.js";
import { faceOf, keptWords, moveWords } from "./moves_model.js";
import type { AnimType, MoveRow } from "./moves_model.js";
import { catalogWords, stillWords } from "./moves_said.js";
import type { Moves } from "./use_moves.js";

type RowOf = (id: string) => MoveRow;
type SetRow = (id: string, change: Partial<MoveRow>) => void;

// Whether the chosen clip pipeline's prompts are written for MiniMax H3.
function writesForH3(moves: Moves): boolean {
  const { workflows, workflow } = moves.knobs;
  const chosen = (workflows || []).find((one) => one.ref === workflow);
  return !!chosen && targetModelOf(chosen.type) === "h3";
}

// What the writer is told the picture shows: whose words, and the way it faces.
async function stillOf(moves: Moves): Promise<string> {
  const { session, source, catalog, character } = moves;
  const words = await stillWords(session.said, source, catalogWords(catalog, source, character));
  return stillText(words, viewOf(faceOf(session.faces).direction), "");
}

export function useH3Writer(moves: Moves, row: RowOf, setRow: SetRow) {
  const [writing, setWriting] = useState<Record<string, boolean>>({});
  const mark = (ids: string[], isOn: boolean) =>
    setWriting((now: Record<string, boolean>) => ({ ...now, ...Object.fromEntries(ids.map((id) => [id, isOn])) }));
  // Each move written at once; a written row unfolds to its text. One failure is said, once.
  const write = async (types: AnimType[]) => {
    const ids = types.map((type) => type.id);
    mark(ids, true);
    try {
      const still = await stillOf(moves);
      const keeps = keptWords(moves.session.keeps);
      const asked = types.map((type) => api.prompts.motion({ still, note: moveWords(row(type.id).text), keeps })
        .then((made) => setRow(type.id, { h3: made.prompt, h3Own: false, open: true })));
      const failed = (await Promise.allSettled(asked)).find((one) => one.status === "rejected");
      if (failed) moves.showBanner.error((failed as PromiseRejectedResult).reason);
    } finally {
      mark(ids, false);
    }
  };
  return {
    writesH3: writesForH3(moves),
    isWriting: (id: string): boolean => !!writing[id],
    isAnyWriting: Object.values(writing).some(Boolean),
    write,
    // The H3 text dropped: the move is sent in the plain words again.
    plain: (id: string) => setRow(id, { h3: null, h3Own: false }),
  };
}

export type H3Writer = ReturnType<typeof useH3Writer>;
