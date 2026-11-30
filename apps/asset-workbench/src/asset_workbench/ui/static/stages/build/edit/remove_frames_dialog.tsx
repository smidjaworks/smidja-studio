// "remove frame 2 from <set>?" (F1): the ask before frames are taken out of the set, in the one
// remove dialog (RemoveDialog). The set's frames with the ones going dimmed in a danger border, what
// goes with them, and for the red button edit's own save (SaveSplitButton, new_set_menu.tsx): its
// caret says what the version does to the current one (save_choice.ts), so "remove frame 2 ·
// save v8" or "remove frame 2 · replace v7". A set keeps at least one frame.

import type { JSX } from "preact";
import { RemoveDialog } from "../../../shared/remove_dialog.js";
import type { ConfirmSlot } from "../../../shared/remove_dialog.js";
import { Thumb } from "../../../shared/thumb.js";
import { MenuButton } from "../../../ui/menus.js";
import { routes } from "./routes.js";
import { framesList } from "./remove_frames.js";
import { SaveSplitButton } from "./new_set_menu.js";
import { replacesNow } from "./save_choice.js";
import type { SaveChoice } from "./save_choice.js";
import type { FrameEntry } from "./live.js";
import { t, tn } from "../../../lib/i18n.js";

type RemoveFramesDialogProps = {
  frames: FrameEntry[];
  indices: number[];
  revision: string;
  // The version the removal saves (remove_frames.ts removalNumber).
  saves: number;
  choice: SaveChoice;
  onRemove: () => Promise<void>;
  onClose: () => void;
};

const titleOf = (set: string, indices: number[]): string => (indices.length === 1
  ? t("remove frame {n} from {set}?", { n: indices[0] + 1, set })
  : tn(indices.length, "remove {n} frame from {set}?", "remove {n} frames from {set}?", { set }));

const goesOf = (indices: number[]): string => (indices.length === 1
  ? t("frame {n} goes; the frames after it move up one. Its hand work and anchors go with it.", { n: indices[0] + 1 })
  : t("frames {list} go; the frames after them move up. Their hand work and anchors go with them.", { list: framesList(indices) }));

// The red button's words, given the save choice.
function actionOf(indices: number[], saves: number, choice: SaveChoice | null): string {
  const one = indices.length === 1;
  if (choice && replacesNow(choice)) {
    return one ? t("remove frame {n} · replace v{v}", { n: indices[0] + 1, v: choice.current })
      : tn(indices.length, "remove {n} frame · replace v{v}", "remove {n} frames · replace v{v}", { v: choice.current });
  }
  return one ? t("remove frame {n} · save v{v}", { n: indices[0] + 1, v: saves })
    : tn(indices.length, "remove {n} frame · save v{v}", "remove {n} frames · save v{v}", { v: saves });
}

// The set's frames, the ones going dimmed in a danger border.
function FramesGoing({ frames, indices, revision }: Pick<RemoveFramesDialogProps, "frames" | "indices" | "revision">): JSX.Element {
  const going = new Set(indices);
  return (
    <div class="remove-frames" role="list" aria-label={t("the set's frames")}>
      {frames.map((f) => (
        <span key={f.index} role="listitem" class={"remove-frame" + (going.has(f.index) ? " gone" : "")}
          title={going.has(f.index) ? t("frame {n} goes", { n: f.index + 1 }) : f.name}>
          <Thumb src={routes.sourceUrl(f.index, 64, revision)} alt={f.name} draggable={false} />
        </span>
      ))}
    </div>
  );
}

export function RemoveFramesDialog({ frames, indices, revision, saves, choice, onRemove, onClose }: RemoveFramesDialogProps): JSX.Element {
  const undone = replacesNow(choice) ? t("v{n} goes, its number is not used again", { n: choice.current })
    : t("a new version on top; v{n} stays to go back to", { n: choice.current });
  const confirm = (yes: ConfirmSlot) => (
    <SaveSplitButton danger disabled={yes.disabled} onClick={yes.onClick} MenuButton={MenuButton}
      label={(now) => (yes.busy ? t("removing…") : actionOf(indices, saves, now))} />
  );
  return (
    <RemoveDialog title={titleOf(choice.set, indices)} undone={undone} confirm={confirm}
      disabled={indices.length >= frames.length} onConfirm={onRemove} onClose={onClose}>
      <FramesGoing frames={frames} indices={indices} revision={revision} />
      <p>{goesOf(indices)}</p>
    </RemoveDialog>
  );
}
