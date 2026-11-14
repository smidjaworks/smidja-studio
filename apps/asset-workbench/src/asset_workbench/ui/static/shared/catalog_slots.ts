// What a catalog slot plays, for every place that draws one: the catalog's reel, line-up and
// player (stages/catalog/), and a character's card on a board (panels/board/cast.ts).

import * as api from "../lib/api.js";
import { sheetAnimUrl } from "./anim_play.js";

type Slot = Schema<"Animation"> | null | undefined;

// What a slot plays, as a url: its own animation file when it has one that is still there, else the
// animation it names on its sheet (`draw`, from the server), else null.
export function playsOf(slot: Slot): string | null {
  if (!slot) return null;
  if (slot.anim_ref && slot.anim_ok !== false) return api.library.imageUrl(slot.anim_ref);
  return slot.draw ? sheetAnimUrl(slot.draw) : null;
}
