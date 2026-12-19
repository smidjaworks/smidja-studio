// A picture for the level (canvas 2026-10-25, board 3): the shared PicturePicker (renders, library,
// disk) in a dialog: the sheet's picker (D18, approved 2026-12-19), a tool's two panes. *place it* sends the choice to /levels/picture, which answers it as a library
// entry (a render or a file is kept as a new one); the editor then places it as a prop or a layer.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { useAction } from "../../ui/action.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { DialogFoot } from "../../ui/dialog_foot.js";
import { PicturePicker, rememberPicture } from "../../shared/picturepicker.js";
import type { PictureChoice } from "../../shared/picturepicker.js";
import { isSendable, sourceOf } from "../../shared/sources.js";
import { t } from "../../lib/i18n.js";

export type PlacedPicture = Answer<"chooseLevelPicture">;
// How a chosen picture is sent: a render or library entry by its id, else the file itself.
export type PictureSource = { render_id?: string; library_id?: string; upload?: { name: string; data: string } };

export function pictureSource(choice: PictureChoice): PictureSource {
  if (isSendable(choice.kind)) return { [sourceOf(choice).field as string]: choice.id }; // a sendable source always names its field
  return { upload: { name: choice.name, data: choice.data as string } }; // a choice that is not sendable is a file read, which carries its data
}

type LevelPictureDialogProps = { areaId: string; title: string; step: string; onPlaced: (answer: PlacedPicture) => void; onClose: () => void };

// `onPlaced({entry_id, w, h, name})` once the picture is in the library.
export function LevelPictureDialog({ areaId, title, step, onPlaced, onClose }: LevelPictureDialogProps): JSX.Element {
  const [picked, setPicked] = useState<PictureChoice | null>(null);
  const { busy: isBusy, problem, run } = useAction({ inline: true });

  const place = (choice: PictureChoice | null): void => {
    if (!choice) return;
    run(() => api.levels.picture({ area_id: areaId, ...pictureSource(choice) }), { onDone: (answer) => { rememberPicture(choice); onPlaced(answer); } });
  };

  return (
    <Dialog size="tool" className="lv-picture" label={title} locked={isBusy} onClose={onClose}>
      <DialogHeader title={title} step={step} onClose={onClose} />
      <PicturePicker panes picked={picked} onPick={setPicked} onUse={(choice) => { setPicked(choice); place(choice); }}
        aside={<DialogError error={problem} />} />
      <DialogFoot onCancel={onClose} commit={t("place it")} busy={isBusy} busyLabel={t("placing…")}
        disabled={!picked} onCommit={() => place(picked)} />
    </Dialog>
  );
}
