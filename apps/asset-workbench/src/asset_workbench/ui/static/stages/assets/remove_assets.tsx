// "Remove for good" on one asset or a selection: the shared RemoveDialog, saying first where the
// chosen are still used (the catalog, a board, a level: what `used:` finds, counted by the
// server), since those are left with a missing picture. Removing stays allowed.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { useAnswer } from "../../lib/hooks.js";
import { t, tn } from "../../lib/i18n.js";
import { RemoveDialog, type UsedRow } from "../../shared/remove_dialog.js";
import { removeWhat } from "./use_states.js";
import type { Entry } from "./assets_model.js";
import type { States } from "./use_states.js";

type Uses = Answer<"assetUses">;

// What is said when the uses cannot be read: the remove is not held up by it.
const UNKNOWN: Uses = { catalog: 0, board: 0, level: 0, frameset: 0 };

// Where the chosen are still used, each with how many of them; null while it is asked.
function usedRows(uses: Uses | null): UsedRow[] | null {
  if (uses === null) return null;
  const rows: Array<[string, number]> = [
    [t("linked in the catalog"), uses.catalog],
    [t("on a board"), uses.board],
    [t("placed in a level"), uses.level],
  ];
  return rows.filter(([, count]) => count > 0);
}

// What stays, in words: the files, and the frame sets built from the chosen.
function staysLine(uses: Uses | null): string {
  const sets = uses && uses.frameset > 0
    ? tn(uses.frameset, "The frame set built from {n} of them keeps its frames.", "The frame sets built from {n} of them keep their frames.")
    : "";
  return [t("A render's file is deleted from the game's renders folder. A file kept from elsewhere stays on disk; only the list forgets it."), sets]
    .filter(Boolean).join(" ");
}

type RemoveAssetsProps = { removing: Entry[]; states: States };

export function RemoveAssets({ removing, states }: RemoveAssetsProps): JSX.Element {
  const ids = removing.map((item) => item.id);
  const [uses] = useAnswer(() => api.assets.uses(ids).catch(() => UNKNOWN), [ids.join("\n")]);
  const isOne = removing.length === 1;
  return <RemoveDialog what={removeWhat(removing)}
    action={isOne ? t("remove for good") : t("remove {n} for good", { n: removing.length })}
    used={usedRows(uses)}
    usedLead={isOne
      ? t("It is still used. What uses it is left with a missing picture or sound:")
      : t("Some are still used. What uses them is left with a missing picture or sound:")}
    stays={staysLine(uses)}
    onConfirm={() => states.remove(removing)} onClose={() => states.setRemoving(null)} />;
}
