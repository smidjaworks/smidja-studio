// What make moves works on (moves.tsx, and a picture's page in assets, stages/assets/
// picture_moves.tsx): the picture, the session that holds what was chosen and written, the
// catalog's anim types, the clip pipeline and its knobs, and the way out.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { useAction } from "../../ui/action.js";
import { useBanner } from "../../ui/banner.js";
import { useProgress } from "../../state/progress.js";
import { forgetSession, reopenDialog, sessionId, useSessionState } from "../../state/dialog_sessions.js";
import { useLaunch } from "../../state/dialog_watch.js";
import { useWorkflowPref, useWorkflows } from "../../shared/edit_workflows.js";
import { usePref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import { isSeedChoice } from "../../shared/render_options.js";
import { canClip } from "../../shared/edit_render.js";
import { MOVES, firstRows, negativeOf, newSession } from "./moves_model.js";
import type { FrameSet, MovesCatalog, MovesCharacter, MovesSession, MovesSource, NegativeField } from "./moves_model.js";
import { catalogWords, readSetup, startOf } from "./moves_said.js";

// The catalog's anim types and characters; empty when reading it failed (the banner says why).
function useMovesCatalog(): [MovesCatalog | null, () => Promise<void>] {
  const showBanner = useBanner();
  const [catalog, setCatalog] = useState<MovesCatalog | null>(null);
  const read = () => api.catalog.read().then(setCatalog).catch((error) => { setCatalog({ anim_types: [], characters: [] }); showBanner.error(error); });
  useEffect(() => { void read(); }, []);
  return [catalog, read];
}

// The clip pipelines, the one chosen, its length knobs, its negative prompt (when its graph has
// one), and the remembered seeds.
function useMovesKnobs() {
  const workflows = useWorkflows();
  const [workflow, setWorkflow] = useWorkflowPref("moves.workflow", workflows, canClip);
  const [seeds, setSeeds] = usePref("moves.seeds", 2, { valid: isSeedChoice });
  const [sameSeed, setSameSeed] = usePref("moves.same_seed", true);
  const [lengthKnobs, setLengthKnobs] = useState<Answer<"getMediaKnobs"> | null>(null);
  const [negative, setNegative] = useState<NegativeField | null>(null);
  // The pipeline's own length knob, so each move can ask for its own length, and its negative
  // prompt, so a move can say what is not wanted (as generate's optional parameters do).
  useEffect(() => {
    setLengthKnobs(null);
    setNegative(null);
    if (!workflow) return undefined;
    // An answer for a pipeline picked before is dropped, so the knobs are always the picked one's.
    let isCurrent = true;
    api.generate.knobs(workflow)
      .then((knobs) => { if (isCurrent) setLengthKnobs(knobs); })
      .catch(() => { if (isCurrent) setLengthKnobs(null); });
    api.generate.params(workflow)
      .then((answer) => { if (isCurrent) setNegative(negativeOf(answer.fields)); })
      .catch(() => { if (isCurrent) setNegative(null); });
    return () => { isCurrent = false; };
  }, [workflow]);
  return { workflows, workflow, setWorkflow, seeds, setSeeds, sameSeed, setSameSeed, lengthKnobs, negative };
}

/**
 * `source`: {key, name, thumb, seed, render?, library?, step?}. `character` ({id, name,
 * directions, owed}) ticks the moves it owes and is who the sheet's moves go to.
 * `onOpen(result, stage)` opens the build half on the set the sheet was packed from.
 * `id` is the session's when it is not the dialog's own, and `onReopen` what leads back to it
 * from the jobs page (a picture's page, stages/assets/picture_moves.tsx).
 */
export type MovesProps = {
  source: MovesSource;
  character?: MovesCharacter | null;
  onClose: () => void;
  onOpen?: ((result: FrameSet, stage: string) => void) | null;
  id?: string;
  onReopen?: () => void;
};

// Everything a step reads: the picture, the session, the catalog, the knobs, the request running,
// and the way out.
export function useMoves({ source, character = null, onClose, onOpen = null, id = sessionId(MOVES, source.key), onReopen = () => reopenDialog(id) }: MovesProps) {
  const { state, update } = useSessionState<MovesSession>(id, newSession);
  // A session kept before the shared words were its own reads as one that says none.
  const session: MovesSession = { ...newSession(), ...state };
  const [catalog, readCatalog] = useMovesCatalog();
  const types = catalog ? catalog.anim_types : [];
  // The rows, once the anim types are known; the shared words start from the game's setup.
  useEffect(() => {
    if (!catalog || session.rows) return;
    update({ rows: firstRows(types, character, session.faces), ...startOf(readSetup(), catalogWords(catalog, source, character)) });
  }, [catalog]);
  const runKey = (typeId: string) => `${id}:${typeId}`;
  // Which step of the asking shows: every open starts on the picture (W1); the pick's way back
  // lands on the moves.
  const [askStep, setAskStep] = useState<1 | 2>(1);
  // The session goes, and its runs with it.
  const finish = () => { forgetSession(id); onClose(); };
  return {
    id, source, character, onClose, onOpen, session, update, catalog, readCatalog, types, onReopen, runKey, finish, launch: useLaunch(id), askStep, setAskStep,
    track: useProgress(), showBanner: useBanner(), knobs: useMovesKnobs(), action: useAction({ inline: true }),
  };
}

export type Moves = ReturnType<typeof useMoves>;
