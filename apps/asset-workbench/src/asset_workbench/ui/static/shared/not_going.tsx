// What an export or a sync leaves out, and why: the level export's dialog, the Godot tab and
// about's sync dialog end with it (`held` of their plans). Nothing left out shows nothing.

import type { JSX } from "preact";
import { t, tw, w } from "../lib/i18n.js";
import { joined } from "../lib/format.js";
import { reasonOf } from "./game_words.js";

type Held = Schema<"HeldBack">;

// Why a level's picture does not go, as features/catalog/exports/level.py (and workbench-export's
// target) say it: a stable few of the server's words, drawn in the page's; another is said as it
// is. A sheet and a sound say their reason with `said` (game_words.ts).
const WHY_HELD = new Set([
  w("no picture"), w("its tileset has no picture"), w("nothing painted"), w("its slot is gone"), w("not approved"), w("no sheet"),
  w("its picture is gone"), w("outside the folder"),
]);

function whyHeld({ why, said }: Held): string {
  if (said) return reasonOf(said, why);
  return WHY_HELD.has(why) ? tw(why) : why;
}

// A line by its words, who says it and in which dialog, as its file is named by an id.
function nameOf({ name, words, speaker, dialog }: Held): string {
  return words ? joined(t("“{words}”", { words }), [speaker, dialog].filter(Boolean).join(", ")) : name;
}

export function NotGoing({ held }: { held: ReadonlyArray<Held> }): JSX.Element | null {
  if (held.length === 0) return null;
  return (
    <div class="stack gap-4" role="group" aria-label={t("not going")}>
      <span class="field-cap">{t("not going")}</span>
      {held.map((one, i) => <span key={i} class="hint"><b>{nameOf(one)}</b>: {whyHeld(one)}</span>)}
    </div>
  );
}
