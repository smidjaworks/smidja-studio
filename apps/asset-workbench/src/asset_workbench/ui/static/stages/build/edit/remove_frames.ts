// Frames taken out of the set (F1): a tile's "remove this frame…", "remove the N checked frames…"
// and Del on the filmstrip ask (remove_frames_dialog.tsx), and the answer is the set's next version
// without them (`POST /build/edit/remove`, remove.py). The server keeps the hand work and the anchors
// by the frames' names, so the page sends what it has not kept yet and is made again on the new
// version, reading them back at their new positions. Offered only where the host keeps versions.

import { routes } from "./routes.js";
import * as marks from "./anchors.js";
import type { MenusEnv } from "./frame_menus.js";
import { replacedText, trimVersions, trimmedText } from "../version_keep.js";
import { joined } from "../../../lib/format.js";
import { tn } from "../../../lib/i18n.js";

type Versions = Answer<"getVersions">;
type Removed = Answer<"removeFrames">;

// What a removal from `index` takes: the checked frames when two or more are, else that frame.
export const removalOf = (index: number, checked: Set<number>): number[] =>
  (checked.size >= 2 ? [...checked].sort((a, b) => a - b) : [index]);

// The version the set ends on: the next, or the one after it when the current is an edit save on
// edit's frames (the frames kept are cut out again on top, so the sheet keeps the hand work).
export function removalNumber(versions: Versions | null | undefined, next: number): number {
  return versions && versions.current !== versions.edit_base ? next + 1 : next;
}

// "2, 4, 5": frames as the page numbers them.
export const framesList = (indices: number[]): string => indices.map((index) => index + 1).join(", ");

// The toast after a removal: the version made, what its `replace` came to, older versions trimmed.
function removedLine(data: Removed, trimmed: number): string {
  const head = tn(data.removed, "removed {n} frame, saved v{v}", "removed {n} frames, saved v{v}", { v: data.version.n });
  return joined(head, data.replaced ? replacedText(data.replaced) : "", trimmedText(trimmed));
}

// Take `indices` out: the work not kept yet kept first, the page's anchors sent, then the page is
// made again on the new version (`onSaved`). A refusal is thrown for the dialog to say.
export async function removeFrames(env: MenusEnv, indices: number[]): Promise<void> {
  const { live, store, held } = env;
  env.setBusy(true);
  try {
    await env.keepWork();
    const withMarks = !marks.isEmpty(held) || store.anchored;
    const anchors = withMarks ? marks.toServer(held, env.survey, live.current.settings.anchors.follow) : null;
    const data = await routes.remove(indices, anchors, env.stage.revision, live.current.replace);
    env.showBanner.done(removedLine(data, await trimVersions()));
    if (env.onSaved) env.onSaved();
  } finally {
    env.setBusy(false);
  }
}
