// "Remove for good" on one asset or a selection: the shared RemoveDialog, saying first where the
// chosen are still used (the catalog, a board, a level: what `used:` finds, counted by the
// server), since those are left with a missing picture. Removing stays allowed, also when what
// uses them cannot be read: the dialog says it does not know, not that nothing uses them.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { useAnswer } from "../../lib/hooks.js";
import { t, tn } from "../../lib/i18n.js";
import { RemoveDialog, type UsedRow } from "../../shared/remove_dialog.js";
import { removeWhat } from "./use_states.js";
import type { Entry } from "./assets_model.js";
import type { States } from "./use_states.js";

type Uses = Answer<"assetUses">;

// Where the chosen are still used, each with how many of them; null while it is asked, none
// when it could not be read (the remove is not held up by it).
function usedRows(uses: Uses | null, isFailed: boolean): UsedRow[] | null {
  if (isFailed) return [];
  if (uses === null) return null;
  const rows: Array<[string, number]> = [
    [t("linked in the catalog"), uses.catalog],
    [t("on a board"), uses.board],
    [t("placed in a level"), uses.level],
  ];
  return rows.filter(([, count]) => count > 0);
}

// What stays, in words: the files (those another game lists too among them), and the frame sets
// built from the chosen; first, when what uses them could not be read, that it is not known.
function staysLine(uses: Uses | null, isFailed: boolean): string {
  const unknown = isFailed ? t("What uses them could not be read: a catalog slot, a board or a level may be left with a missing picture or sound.") : "";
  const sets = uses && uses.frameset > 0
    ? tn(uses.frameset, "The frame set built from {n} of them keeps its frames.", "The frame sets built from {n} of them keep their frames.")
    : "";
  const elsewhere = uses && uses.other_games > 0
    ? tn(uses.other_games, "{n} file is listed by another game too, so it stays on disk.", "{n} files are listed by another game too, so they stay on disk.")
    : "";
  return [unknown, t("A render's file is deleted from the game's renders folder. A file kept from elsewhere stays on disk; only the list forgets it."), elsewhere, sets]
    .filter(Boolean).join(" ");
}

type RemoveAssetsProps = { removing: Entry[]; states: States };

export function RemoveAssets({ removing, states }: RemoveAssetsProps): JSX.Element {
  const ids = removing.map((item) => item.id);
  const uses = useAnswer(() => api.assets.uses(ids), [ids.join("\n")]);
  const isFailed = uses.error !== null;
  const isOne = removing.length === 1;
  return <RemoveDialog what={removeWhat(removing)}
    action={isOne ? t("remove for good") : t("remove {n} for good", { n: removing.length })}
    used={usedRows(uses.answer, isFailed)}
    usedLead={isOne
      ? t("It is still used. What uses it is left with a missing picture or sound:")
      : t("Some are still used. What uses them is left with a missing picture or sound:")}
    stays={staysLine(uses.answer, isFailed)}
    onConfirm={() => states.remove(removing)} onClose={() => states.setRemoving(null)} />;
}
