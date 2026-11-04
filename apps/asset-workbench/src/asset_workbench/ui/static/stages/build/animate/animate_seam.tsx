// When the loop jumps where it starts again: the two frames, how far apart they are against a
// typical step, and what would close it. `inLoop` when it is a run's loop until the game says
// that jumps: there and back is not offered then (that loop plays forwards).

import type { JSX } from "preact";
import * as api from "../api.js";
import type { Seam } from "./animate_model.js";

type SeamCardProps = {
  seam: Seam;
  onShow: () => void;
  onBoomerang: () => void;
  onFine: () => void;
  inLoop: boolean;
  v: string;
};

export function SeamCard({ seam, onShow, onBoomerang, onFine, inLoop, v }: SeamCardProps): JSX.Element {
  return (
    <div class="seam-card" role="group" aria-label="loop seam">
      <div class="seam-pair">
        <img src={api.animate.thumbUrl(seam.from, 96, v)} alt={"frame " + (seam.from + 1)} />
        <span aria-hidden="true">→</span>
        <img src={api.animate.thumbUrl(seam.to, 96, v)} alt={"frame " + (seam.to + 1)} />
      </div>
      <div class="seam-text">
        <b>the loop jumps where it starts again</b>
        <span>frame {seam.from + 1} to {seam.to + 1} differs by {seam.difference.toFixed(2)}; a typical step
          is {seam.typical.toFixed(2)}. Frame {seam.from + 1} may be a frame too many (take it out of the
          {" "}{inLoop ? "loop" : "animation"}){inLoop ? "." : ", or the cycle may need to play there and back."}</span>
      </div>
      <button class="btn tonal" onClick={onShow}>show the seam</button>
      {!inLoop && <button class="btn tonal" onClick={onBoomerang}>play there and back</button>}
      <button class="btn text" onClick={onFine}>it is fine</button>
    </div>
  );
}
