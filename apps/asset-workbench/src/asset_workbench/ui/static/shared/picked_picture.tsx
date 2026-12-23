// The picture a dialog works from, once it is chosen (describe, split into layers): small, with its
// name and what it is, and *change picture*, which goes back to the picker.
//
//   <PickedPicture picked={picked} disabled={isRunning} onChange={() => setChoosing(true)} />

import type { JSX } from "preact";
import { t } from "../lib/i18n.js";
import type { PictureChoice } from "./picturepicker.js";
import { Thumb } from "./thumb.js";

type PickedPictureProps = { picked: Pick<PictureChoice, "name" | "detail" | "preview">; disabled: boolean; onChange: () => void };

export function PickedPicture({ picked, disabled, onChange }: PickedPictureProps): JSX.Element {
  return (
    <div class="dsc-picked">
      <Thumb src={picked.preview} lazy={false} />
      <span class="hint grow"><b>{picked.name}</b><br />{picked.detail}</span>
      <button type="button" class="btn tonal small" disabled={disabled} onClick={onChange}>{t("change picture")}</button>
    </div>
  );
}
