// Recolour's two ends (the colours tab's foot): the look laid on this set's frames in place, as
// one undo step, and the look handed to the host for new sets (recolour_dialog.tsx asks which).

import { hexToRgb } from "./pixels.js";
import { ensureLoaded, exportStore } from "./store.js";
import { movedColour, sorterOf } from "../../../shared/colour_math.js";
import type { Moves, Table } from "../../../shared/colour_math.js";
import { locked, renamed } from "../../../shared/colour_table.js";
import { recolourFrames } from "./colour_over.js";
import type { Editor } from "./editor.js";
import { t, tn } from "../../../lib/i18n.js";

// What the host's onRecolour is handed: the look, the sets, the hand work and the two switches.
export type RecolourAsk = BodyOf<"recolourSets">;
export type OnRecolour = (body: RecolourAsk) => Promise<unknown>;

// `found` with the names and locks of the groups the look moved, on the groups their colours
// landed in (the server carries those of a group that kept its colour).
function carried(before: Table, moves: Moves, found: Table): Table {
  const sorter = sorterOf(found);
  let out = found;
  for (const group of before.groups) {
    if (!group.name && !group.locked) continue;
    const place = sorter(...movedColour(...hexToRgb(group.colour), group, moves[group.id] || {}));
    if (place < 0) continue;
    const landed = found.groups[place];
    if (group.name && !landed.name) out = renamed(out, landed.id, group.name);
    if (group.locked) out = locked(out, landed.id, true);
  }
  return out;
}

// The groups found again on the recoloured frames, the moved groups' names with them.
async function findAfter(e: Editor, before: Table, moves: Moves): Promise<void> {
  const found = await e.colours.find();
  if (!found) return;
  const named = carried(before, moves, found);
  if (named !== found) await e.colours.change(named);
}

// The look in hand laid on every frame of this set, in place: one step, which undo takes back on
// all of them. The moves rest after it, and the groups are found again, since the colours moved.
export async function recolourHere(e: Editor): Promise<void> {
  const { colours, folder } = e;
  const { paint, table, moves } = colours;
  if (!paint || !table) return;
  e.setBusy(true);
  try {
    const frames = await Promise.all(e.frames.map((entry) => ensureLoaded(folder, entry.index)));
    const changed = recolourFrames(frames, paint, t("recolour"));
    e.work.pointer.finishOps(changed);
    colours.rest();
    e.showBanner.done(tn(changed.length, "recoloured {n} frame; undo takes it back", "recoloured {n} frames; undo takes them back as one step"));
    await findAfter(e, table, moves);
  } catch (error) {
    e.showBanner.error(error as Error); // a frame that would not load says why
  } finally {
    e.setBusy(false);
  }
}

// The look laid on `sets` as new sets by the host; this page is made again on the open set's, so
// it stays busy until then (as a derive does, actions.ts).
export async function recolourSets(e: Editor, name: string, sets: string[], options: { pack: boolean; variant: boolean }): Promise<void> {
  const { colours } = e;
  if (!e.onRecolour || !colours.table) return;
  e.setBusy(true);
  try {
    await e.kept.keepWork();
    await e.onRecolour({
      look: { name, groups: colours.moved, table: colours.table }, sets,
      // The schema says the hand work loosely (an object per frame), as derive's does.
      frames: exportStore(e.store) as unknown as RecolourAsk["frames"], revision: e.stage.revision, ...options,
    });
  } catch (error) {
    e.showBanner.error(error as Error); // whatever the host throws is shown as it is
    e.setBusy(false);
  }
}
