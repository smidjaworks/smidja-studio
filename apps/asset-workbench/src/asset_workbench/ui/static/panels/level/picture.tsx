// Another picture for a prop or a background layer: the shared PicturePicker (renders, library, disk)
// in a dialog, a tool's two panes (D18, approved 2026-12-19), since it fills a field; what is added
// anew comes from the shelf (shelf.tsx). *use it* sends the choice to /levels/picture, which answers
// it as a library entry (a render or a file is kept as a new one).

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { useAction } from "../../ui/action.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { DialogFoot } from "../../ui/dialog_foot.js";
import { PicturePicker, pictureSource, rememberPicture } from "../../shared/picturepicker.js";
import type { PictureChoice } from "../../shared/picturepicker.js";
import { t } from "../../lib/i18n.js";

export type PlacedPicture = Answer<"chooseLevelPicture">;

type LevelPictureDialogProps = { areaId: string; title: string; onPlaced: (answer: PlacedPicture) => void; onClose: () => void };

// `onPlaced({entry_id, w, h, name})` once the picture is in the library.
export function LevelPictureDialog({ areaId, title, onPlaced, onClose }: LevelPictureDialogProps): JSX.Element {
  const [picked, setPicked] = useState<PictureChoice | null>(null);
  const { busy: isBusy, problem, run } = useAction({ inline: true });

  const place = (choice: PictureChoice | null): void => {
    if (!choice) return;
    run(() => api.levels.picture({ area_id: areaId, ...pictureSource(choice) }), { onDone: (answer) => { rememberPicture(choice); onPlaced(answer); } });
  };

  return (
    <Dialog size="tool" className="lv-picture" label={title} locked={isBusy} onClose={onClose}>
      <DialogHeader title={title} step={t("replace")} onClose={onClose} />
      <PicturePicker picked={picked} onPick={setPicked} onUse={(choice) => { setPicked(choice); place(choice); }}
        aside={<DialogError error={problem} />} />
      <DialogFoot onCancel={onClose} commit={t("use it")} busy={isBusy} busyLabel={t("placing…")}
        disabled={!picked} onCommit={() => place(picked)} />
    </Dialog>
  );
}
