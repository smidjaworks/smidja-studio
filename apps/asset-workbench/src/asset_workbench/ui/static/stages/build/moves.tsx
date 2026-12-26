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
// moves_model.ts's, and moves_said.ts's for the shared words and the game's setup; what every step
// reads is use_moves.ts's, which a picture's page in assets (stages/assets/picture_moves.tsx) uses too.

import type { ComponentChildren, JSX } from "preact";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { EmptyState, GoTo } from "../../ui/empty.js";
import { t } from "../../lib/i18n.js";
import { ComfyNotice } from "../../shared/comfy_status.js";
import { useMoves } from "./use_moves.js";
import type { Moves, MovesProps } from "./use_moves.js";
import { AskBody, AskFoot, useAsk } from "./moves_ask.js";
import { PictureBody, PictureFoot } from "./moves_picture.js";
import { PickBody, PickFoot } from "./moves_pick.js";
import { MovesSheet, SheetFoot } from "./moves_sheet.js";

export { FACES, KEEPS, MOVES, instructionOf, lengthOverride, motionOf, openMoves } from "./moves_model.js";
export type { MovesCharacter, MovesLive, MovesOpen, MovesSession } from "./moves_model.js";

export function MovesDialog(props: MovesProps): JSX.Element {
  const moves = useMoves(props);
  const ask = useAsk(moves);
  const { phase } = moves.session;
  if (phase === "ask" && moves.catalog && !moves.types.length) {
    return <MovesShell moves={moves} foot={<button type="button" class="btn text" onClick={moves.onClose}>{t("close")}</button>}>
      <NoAnimTypes />
    </MovesShell>;
  }
  if (phase === "ask" && moves.askStep === 1) {
    return <MovesShell moves={moves} className="moves-asking" step={t("1 of 2 · the picture")} foot={<PictureFoot moves={moves} />}>
      <PictureBody moves={moves} ask={ask} />
    </MovesShell>;
  }
  if (phase === "ask") {
    return <MovesShell moves={moves} className="moves-asking" step={t("2 of 2 · the moves")} foot={<AskFoot moves={moves} ask={ask} />}>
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
    <Dialog label={t("make moves")} size="tool" wide className={"rot moves " + className} locked={action.busy} onClose={onClose}>
      <DialogHeader title={t("make moves of {name}", { name: source.name })} step={step || source.step || ""} onClose={onClose} />
      <div class="dialog-body"><ComfyNotice compact pipeline={moves.knobs.workflow} />{children}<DialogError error={action.problem} /></div>
      <div class="dialog-footer">{foot}</div>
    </Dialog>
  );
}

export function NoAnimTypes(): JSX.Element {
  return (
    <EmptyState inline needs title={t("no animation types yet")}
      action={<GoTo href="#/catalog/setup">{t("catalog setup")}</GoTo>}>
      {t("The moves are the game's animation types: add idle, walk and the rest in the catalog's setup.")}
    </EmptyState>
  );
}
