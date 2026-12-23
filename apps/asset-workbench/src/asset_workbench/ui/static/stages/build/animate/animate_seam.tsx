// When the loop jumps where it starts again: the two frames, how far apart they are against a
// typical step, and what would close it. `inLoop` when it is a run's loop until the game says
// that jumps: there and back is not offered then (that loop plays forwards). The scene draws it
// too (canvas MLVWGWDS26dGAm4NevsYAT, U2): its seam is between composed positions (`positions`),
// its pictures its own (`thumbOf`), and without `onBoomerang` there and back is not offered.

import type { JSX } from "preact";
import type { Seam } from "./animate_model.js";
import { t } from "../../../lib/i18n.js";
import { Thumb } from "../../../shared/thumb.js";

type SeamCardProps = {
  seam: Seam;
  onShow: () => void;
  onBoomerang?: (() => void) | null;
  onFine: () => void;
  inLoop?: boolean;
  // A frame's small picture (96 px), by the seam's `from` and `to`.
  thumbOf: (frame: number) => string;
  // The seam is between composed positions, not sheet frames.
  positions?: boolean;
};

// The numbers the seam's sentence says.
const seamWords = (seam: Seam) => ({ from: seam.from + 1, to: seam.to + 1, by: seam.difference.toFixed(2), typical: seam.typical.toFixed(2) });

export function SeamCard({ seam, onShow, onBoomerang = null, onFine, inLoop = false, thumbOf, positions = false }: SeamCardProps): JSX.Element {
  const name = (n: number) => (positions ? t("position {n}", { n: n + 1 }) : t("frame {n}", { n: n + 1 }));
  return (
    <div class="seam-card" role="group" aria-label={t("loop seam")}>
      <div class="seam-pair">
        <Thumb src={thumbOf(seam.from)} alt={name(seam.from)} lazy={false} />
        <span aria-hidden="true">→</span>
        <Thumb src={thumbOf(seam.to)} alt={name(seam.to)} lazy={false} />
      </div>
      <div class="seam-text">
        <b>{t("the loop jumps where it starts again")}</b>
        <span>{positions
          ? t("position {from} to {to} differs by {by}; a typical step is {typical}.", seamWords(seam))
          : inLoop
          ? t("frame {from} to {to} differs by {by}; a typical step is {typical}. Frame {from} may be a frame too many (take it out of the loop).", seamWords(seam))
          : t("frame {from} to {to} differs by {by}; a typical step is {typical}. Frame {from} may be a frame too many (take it out of the animation), or the cycle may need to play there and back.", seamWords(seam))}</span>
      </div>
      <button type="button" class="btn tonal" onClick={onShow}>{t("show the seam")}</button>
      {!inLoop && onBoomerang && <button type="button" class="btn tonal" onClick={onBoomerang}>{t("play there and back")}</button>}
      <button type="button" class="btn text" onClick={onFine}>{t("it is fine")}</button>
    </div>
  );
}
