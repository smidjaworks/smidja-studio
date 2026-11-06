// When the loop jumps where it starts again: the two frames, how far apart they are against a
// typical step, and what would close it. `inLoop` when it is a run's loop until the game says
// that jumps: there and back is not offered then (that loop plays forwards).

import type { JSX } from "preact";
import * as api from "../api.js";
import type { Seam } from "./animate_model.js";
import { t } from "../../../lib/i18n.js";
import { Thumb } from "../../../shared/thumb.js";

type SeamCardProps = {
  seam: Seam;
  onShow: () => void;
  onBoomerang: () => void;
  onFine: () => void;
  inLoop: boolean;
  v: string;
};

// The numbers the seam's sentence says.
const seamWords = (seam: Seam) => ({ from: seam.from + 1, to: seam.to + 1, by: seam.difference.toFixed(2), typical: seam.typical.toFixed(2) });

export function SeamCard({ seam, onShow, onBoomerang, onFine, inLoop, v }: SeamCardProps): JSX.Element {
  return (
    <div class="seam-card" role="group" aria-label={t("loop seam")}>
      <div class="seam-pair">
        <Thumb src={api.animate.thumbUrl(seam.from, 96, v)} alt={t("frame {n}", { n: seam.from + 1 })} lazy={false} />
        <span aria-hidden="true">→</span>
        <Thumb src={api.animate.thumbUrl(seam.to, 96, v)} alt={t("frame {n}", { n: seam.to + 1 })} lazy={false} />
      </div>
      <div class="seam-text">
        <b>{t("the loop jumps where it starts again")}</b>
        <span>{inLoop
          ? t("frame {from} to {to} differs by {by}; a typical step is {typical}. Frame {from} may be a frame too many (take it out of the loop).", seamWords(seam))
          : t("frame {from} to {to} differs by {by}; a typical step is {typical}. Frame {from} may be a frame too many (take it out of the animation), or the cycle may need to play there and back.", seamWords(seam))}</span>
      </div>
      <button class="btn tonal" onClick={onShow}>{t("show the seam")}</button>
      {!inLoop && <button class="btn tonal" onClick={onBoomerang}>{t("play there and back")}</button>}
      <button class="btn text" onClick={onFine}>{t("it is fine")}</button>
    </div>
  );
}
