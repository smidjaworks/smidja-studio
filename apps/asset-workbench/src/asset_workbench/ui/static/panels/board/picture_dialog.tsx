// The board's "a picture" (board.tsx): the shared picture picker in a dialog, which puts the
// picture chosen on the board's server side before the board places it. The board takes what
// moves too (`moving`): the library's animations beside its pictures and sheets. With `sounds` it
// is the board's "a sound": the same picker on the tracks kept in assets, which the server answers
// as a sound.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { useAction } from "../../ui/action.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { PicturePicker, rememberPicture } from "../../shared/picturepicker.js";
import type { PictureChoice } from "../../shared/picturepicker.js";
import { isSendable, sourceOf } from "../../shared/sources.js";
import { t } from "../../lib/i18n.js";

export type BoardPicture = Answer<"chooseBoardPicture">;

type BoardPictureDialogProps = { sounds?: boolean; onPicked: (answer: BoardPicture) => void; onClose: () => void };

// What the server is sent for a choice: a render or library entry by its id, else the file itself.
function bodyOf(choice: PictureChoice): BodyOf<"chooseBoardPicture"> {
  if (isSendable(choice.kind)) return { [sourceOf(choice).field as string]: choice.id }; // a sendable source always names its field
  return { upload: { name: choice.name, data: choice.data as string } }; // a choice that is not sendable is a file read, which carries its data
}

// The picture dialog: the shared picker; `onPicked(answer)` once the board has the picture.
export function BoardPictureDialog({ sounds = false, onPicked, onClose }: BoardPictureDialogProps): JSX.Element {
  const [picked, setPicked] = useState<PictureChoice | null>(null);
  const { busy: isBusy, problem, run } = useAction({ inline: true });
  const put = (choice: PictureChoice | null) => {
    if (!choice) return;
    run(() => api.board.picture(bodyOf(choice)), { onDone: (answer) => { if (!sounds) rememberPicture(choice); onPicked(answer); } });
  };
  return (
    <Dialog size="large" wide className="bd-picture" label={sounds ? t("a sound for the board") : t("a picture for the board")} locked={isBusy} onClose={onClose}>
      <DialogHeader title={sounds ? t("a sound for the board") : t("a picture for the board")} onClose={onClose} />
      <div class="dialog-body">
        <PicturePicker moving={!sounds} tracks={sounds} picked={picked} onPick={setPicked} onUse={(choice) => { setPicked(choice); put(choice); }} />
        <DialogError error={problem} />
      </div>
      <div class="dialog-footer">
        <button type="button" class="btn text" disabled={isBusy} onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={!picked || isBusy} aria-busy={isBusy} onClick={() => put(picked)}>
          {isBusy ? t("putting it on…") : t("put it on the board")}</button>
      </div>
    </Dialog>
  );
}
