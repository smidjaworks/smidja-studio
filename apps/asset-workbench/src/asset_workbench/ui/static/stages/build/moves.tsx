// Make moves (movement set canvas 2026-11-02, M1 + M3 + M4 + M5): one picture of a character
// through a clip pipeline that takes a picture (MiniMax H3), a clip per move the game names in
// its animation types (idle, walk, run…). Then one clip is picked per move, its loop checked, and
// each picked clip runs the clip lane's steps (extract, pick, remove background) before every move
// is packed onto one sheet, an animation per move (the atlas's sets); a catalog character gets
// each move as its anim type. Opened from a picture in assets (its ⋯ menu, the viewer, the
// selection bar's more) and from a character's portrait in the catalog (make ▾ › moves…).
// The clips wait on the render line with the dialog closed; opened again, it is where it was.
//
// The steps are moves_ask.tsx (the moves and their words), moves_pick.tsx (a clip per move) and
// moves_sheet.tsx (the moves to one sheet, then the catalog); what they work out is moves_model.ts's.

import type { ComponentChildren, JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { EmptyState, GoTo } from "../../ui/empty.js";
import { useAction } from "../../ui/action.js";
import { useBanner } from "../../ui/banner.js";
import { useProgress } from "../../state/progress.js";
import { forgetEdit } from "../../shared/edit_render.js";
import { useWorkflowPref, useWorkflows } from "../../shared/edit_workflows.js";
import { usePref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import { SEEDS, canClip, firstRows, newSession } from "./moves_model.js";
import type { FrameSet, MovesCatalog, MovesCharacter, MovesSession, MovesSource } from "./moves_model.js";
import { AskBody, AskFoot, useAsk } from "./moves_ask.js";
import { PickBody, PickFoot } from "./moves_pick.js";
import { MovesSheet, SheetFoot } from "./moves_sheet.js";

export { FACES, KEEPS, instructionOf, lengthOverride, motionOf } from "./moves_model.js";

// What the dialog had reached, by picture: it outlives the dialog, not a reload (deliberately
// module state, so closing it while the clips render loses nothing).
const sessions = new Map<string, MovesSession>();

type SessionChange = Partial<MovesSession> | ((now: MovesSession) => Partial<MovesSession>);

// The session of this picture, and a change to it that is remembered for the next opening.
function useMovesSession(sourceKey: string) {
  const [session, setSession] = useState<MovesSession>(() => sessions.get(sourceKey) || newSession());
  const update = (change: SessionChange) => setSession((now: MovesSession) => {
    const next = { ...now, ...(typeof change === "function" ? change(now) : change) };
    sessions.set(sourceKey, next);
    return next;
  });
  return { session, update };
}

// The catalog's anim types and characters; empty when reading it failed (the banner says why).
function useMovesCatalog(): MovesCatalog | null {
  const showBanner = useBanner();
  const [catalog, setCatalog] = useState<MovesCatalog | null>(null);
  useEffect(() => {
    api.catalog.read().then(setCatalog).catch((error) => { setCatalog({ anim_types: [], characters: [] }); showBanner.error(error); });
  }, []);
  return catalog;
}

// The clip pipelines, the one chosen, its length knobs, and the remembered seeds.
function useMovesKnobs() {
  const workflows = useWorkflows();
  const [workflow, setWorkflow] = useWorkflowPref("moves.workflow", workflows, canClip);
  const [seeds, setSeeds] = usePref("moves.seeds", 2, { valid: (count) => typeof count === "number" && SEEDS.includes(count) });
  const [sameSeed, setSameSeed] = usePref("moves.same_seed", true);
  const [lengthKnobs, setLengthKnobs] = useState<Answer<"getMediaKnobs"> | null>(null);
  // The pipeline's own length knob, so each move can ask for its own length.
  useEffect(() => {
    setLengthKnobs(null);
    if (workflow) api.generate.knobs(workflow).then(setLengthKnobs).catch(() => setLengthKnobs(null));
  }, [workflow]);
  return { workflows, workflow, setWorkflow, seeds, setSeeds, sameSeed, setSameSeed, lengthKnobs };
}

/**
 * `source`: {key, name, thumb, seed, render?, library?, step?}. `character` ({id, name,
 * directions, owed}) ticks the moves it owes and is who the sheet's moves go to.
 * `onOpen(result, stage)` opens the build half on the set the sheet was packed from.
 */
type MovesDialogProps = {
  source: MovesSource;
  character?: MovesCharacter | null;
  onClose: () => void;
  onOpen?: ((result: FrameSet, stage: string) => void) | null;
};

// Everything a step reads: the picture, the session, the catalog, the knobs, the request running,
// and the way out.
function useMoves({ source, character = null, onClose, onOpen = null }: MovesDialogProps) {
  const { session, update } = useMovesSession(source.key);
  const catalog = useMovesCatalog();
  const types = catalog ? catalog.anim_types : [];
  useEffect(() => {
    if (!catalog || session.rows) return;
    update({ rows: firstRows(types, character, session.faces) });
  }, [catalog]);
  const runKey = (typeId: string) => `moves:${source.key}:${typeId}`;
  const finish = () => {
    for (const move of session.asked) forgetEdit(runKey(move.id));
    sessions.delete(source.key);
    onClose();
  };
  return {
    source, character, onClose, onOpen, session, update, catalog, types, runKey, finish,
    track: useProgress(), showBanner: useBanner(), knobs: useMovesKnobs(), action: useAction({ inline: true }),
  };
}

export type Moves = ReturnType<typeof useMoves>;

export function MovesDialog(props: MovesDialogProps): JSX.Element {
  const moves = useMoves(props);
  const ask = useAsk(moves);
  const { phase } = moves.session;
  if (phase === "ask" && moves.catalog && !moves.types.length) {
    return <MovesShell moves={moves} foot={<button type="button" class="btn text" onClick={moves.onClose}>{t("close")}</button>}>
      <NoAnimTypes />
    </MovesShell>;
  }
  if (phase === "ask") {
    return <MovesShell moves={moves} className="moves-asking" foot={<AskFoot moves={moves} ask={ask} />}>
      <AskBody moves={moves} ask={ask} />
    </MovesShell>;
  }
  if (phase === "pick") {
    return <MovesShell moves={moves} className="rot-pick" foot={<PickFoot moves={moves} />}><PickBody moves={moves} /></MovesShell>;
  }
  return <MovesShell moves={moves} className="rot-pick moves-sheet" foot={<SheetFoot moves={moves} />}>
    <MovesSheet moves={moves} />
  </MovesShell>;
}

type MovesShellProps = { moves: Moves; foot: ComponentChildren; className?: string; children: ComponentChildren };

// The dialog every step draws in: the title, the step's body with the problem under it, the foot.
function MovesShell({ moves, foot, className = "", children }: MovesShellProps): JSX.Element {
  const { source, onClose, action } = moves;
  return (
    <Dialog label={t("make moves")} size="large" className={"rot moves " + className} locked={action.busy} onClose={onClose}>
      <DialogHeader title={t("make moves of {name}", { name: source.name })} step={source.step || ""} onClose={onClose} />
      <div class="dialog-body">{children}{action.problem && <p class="rot-err" role="alert">{action.problem}</p>}</div>
      <div class="dialog-footer">{foot}</div>
    </Dialog>
  );
}

function NoAnimTypes(): JSX.Element {
  return (
    <EmptyState inline needs title={t("no animation types yet")}
      action={<GoTo href="#/catalog/setup">{t("catalog setup")}</GoTo>}>
      {t("The moves are the game's animation types: add idle, walk and the rest in the catalog's setup.")}
    </EmptyState>
  );
}
