// Make moves (movement set canvas 2026-11-02, M1 + M3 + M4 + M5): one picture of a character
// through a clip pipeline that takes a picture (MiniMax H3), a clip per move the game names in
// its animation types (idle, walk, run…). Then one clip is picked per move, its loop checked, and
// each picked clip runs the clip lane's steps (extract, pick, remove background) before every move
// is packed onto one sheet, an animation per move (the atlas's sets); a catalog character gets
// each move as its anim type. Opened from a picture in assets (its ⋯ menu, the viewer, the
// selection bar's more) and from a character's portrait in the catalog (make ▾ › moves…).
// Asking for the clips closes the dialog (make from canvas 2026-11-15, 4A): they wait on the render
// line, the title bar's jobs pill follows them, and its strip's "pick the clips…" opens the dialog
// again where it was, after a reload too (state/dialog_sessions.ts holds the session). The shell
// draws it over any place (app/session_dialogs.tsx).
//
// The steps are moves_picture.tsx (the picture: the clip's canvas, moves_canvas.ts and
// moves_canvas_view.tsx, over moves_shared.tsx what every move shares), moves_ask.tsx (the moves
// and their words: moves_row.tsx a move's row and what is sent for it, moves_h3.ts the writer
// that writes it for MiniMax H3), moves_pick.tsx (a clip per move)
// and moves_sheet.tsx (the moves to one sheet, then the catalog); what they work out is
// moves_model.ts's, and moves_said.ts's for the shared words and the game's setup.

import type { ComponentChildren, JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { EmptyState, GoTo } from "../../ui/empty.js";
import { useAction } from "../../ui/action.js";
import { useBanner } from "../../ui/banner.js";
import { useProgress } from "../../state/progress.js";
import { forgetSession, sessionId, useSessionState } from "../../state/dialog_sessions.js";
import { useLaunch } from "../../state/dialog_watch.js";
import { useWorkflowPref, useWorkflows } from "../../shared/edit_workflows.js";
import { usePref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import { isSeedChoice } from "../../shared/render_options.js";
import { t } from "../../lib/i18n.js";
import { ComfyNotice } from "../../shared/comfy_status.js";
import { MOVES, canClip, firstRows, negativeOf, newSession } from "./moves_model.js";
import type { FrameSet, MovesCatalog, MovesCharacter, MovesSession, MovesSource, NegativeField } from "./moves_model.js";
import { catalogWords, readSetup, startOf } from "./moves_said.js";
import { AskBody, AskFoot, useAsk } from "./moves_ask.js";
import { PictureBody, PictureFoot } from "./moves_picture.js";
import { PickBody, PickFoot } from "./moves_pick.js";
import { MovesSheet, SheetFoot } from "./moves_sheet.js";

export { FACES, KEEPS, MOVES, instructionOf, lengthOverride, motionOf, openMoves } from "./moves_model.js";
export type { MovesCharacter, MovesLive, MovesOpen, MovesSession } from "./moves_model.js";


// The catalog's anim types and characters; empty when reading it failed (the banner says why).
function useMovesCatalog(): MovesCatalog | null {
  const showBanner = useBanner();
  const [catalog, setCatalog] = useState<MovesCatalog | null>(null);
  useEffect(() => {
    api.catalog.read().then(setCatalog).catch((error) => { setCatalog({ anim_types: [], characters: [] }); showBanner.error(error); });
  }, []);
  return catalog;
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
    if (!workflow) return;
    api.generate.knobs(workflow).then(setLengthKnobs).catch(() => setLengthKnobs(null));
    api.generate.params(workflow).then((answer) => setNegative(negativeOf(answer.fields))).catch(() => setNegative(null));
  }, [workflow]);
  return { workflows, workflow, setWorkflow, seeds, setSeeds, sameSeed, setSameSeed, lengthKnobs, negative };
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
  const id = sessionId(MOVES, source.key);
  const { state, update } = useSessionState<MovesSession>(id, newSession);
  // A session kept before the shared words were its own reads as one that says none.
  const session: MovesSession = { ...newSession(), ...state };
  const catalog = useMovesCatalog();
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
    id, source, character, onClose, onOpen, session, update, catalog, types, runKey, finish, launch: useLaunch(id), askStep, setAskStep,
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
  if (phase === "ask" && moves.askStep === 1) {
    return <MovesShell moves={moves} className="moves-asking" step={t("1 / 2 · the picture")} foot={<PictureFoot moves={moves} />}>
      <PictureBody moves={moves} ask={ask} />
    </MovesShell>;
  }
  if (phase === "ask") {
    return <MovesShell moves={moves} className="moves-asking" step={t("2 / 2 · the moves")} foot={<AskFoot moves={moves} ask={ask} />}>
      <AskBody moves={moves} ask={ask} />
    </MovesShell>;
  }
  if (phase === "pick") {
    return <MovesShell moves={moves} className="rot-pick moves-picking" foot={<PickFoot moves={moves} />}><PickBody moves={moves} /></MovesShell>;
  }
  return <MovesShell moves={moves} className="rot-pick moves-sheet" foot={<SheetFoot moves={moves} />}>
    <MovesSheet moves={moves} />
  </MovesShell>;
}

type MovesShellProps = { moves: Moves; foot: ComponentChildren; className?: string; step?: string; children: ComponentChildren };

// The dialog every step draws in: the title, the step's body with the problem under it, the foot.
function MovesShell({ moves, foot, className = "", step = "", children }: MovesShellProps): JSX.Element {
  const { source, onClose, action } = moves;
  return (
    <Dialog label={t("make moves")} size="large" wide className={"rot moves " + className} locked={action.busy} onClose={onClose}>
      <DialogHeader title={t("make moves of {name}", { name: source.name })} step={step || source.step || ""} onClose={onClose} />
      <div class="dialog-body"><ComfyNotice compact />{children}<DialogError error={action.problem} /></div>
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
