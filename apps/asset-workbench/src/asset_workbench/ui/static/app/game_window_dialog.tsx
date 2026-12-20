// "open moss imps": where another game opens, as IntelliJ asks (ADR 0009, answer 1). *new window*
// is the commit, *this window* the one other way; *remember my choice* keeps the answer, and
// settings › window changes it back to asking.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { t } from "../lib/i18n.js";
import { setGameWindowChoice } from "../lib/game_window.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { Check, checkedOf } from "../ui/toggles.js";
import type { GameWhere, GameWindowAsk } from "./game_switch.js";

type GameWindowDialogProps = { game: GameWindowAsk; onPick: (where: GameWhere) => void; onClose: () => void };

export function GameWindowDialog({ game, onPick, onClose }: GameWindowDialogProps): JSX.Element {
  const [isRemembered, setRemembered] = useState(false);
  const title = t("open {game}", { game: game.label });
  const pick = (where: GameWhere): void => {
    if (isRemembered) setGameWindowChoice(where);
    onClose();
    onPick(where);
  };
  return (
    <Dialog size="question" className="game-window-dialog" label={title} onClose={onClose}>
      <DialogHeader title={title} onClose={onClose} />
      <div class="dialog-body">
        <p>{t("in this window, in place of the game it shows, or in a window of its own?")}</p>
        <Check label={t("remember my choice")} checked={isRemembered} onChange={(event) => setRemembered(checkedOf(event))}
          title={t("settings › window changes it back")} />
      </div>
      <DialogFoot onCancel={onClose} second={{ label: t("this window"), onClick: () => pick("here") }}
        commit={t("new window")} onCommit={() => pick("new")} />
    </Dialog>
  );
}
