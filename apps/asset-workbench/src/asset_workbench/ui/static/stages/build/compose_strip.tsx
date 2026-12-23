// A set's frames in a row, the ones a layer uses lit and the rest faded. Click sets where the
// window starts; shift-click (or right-click) sets where it ends.

import type { JSX } from "preact";
import * as api from "./api.js";
import { t } from "../../lib/i18n.js";

type FrameStripProps = { set: string; count: number; range: number[]; onRange: (first: number, last: number) => void };

export function FrameStrip({ set, count, range, onRange }: FrameStripProps): JSX.Element {
  const [first, last] = range;
  const pick = (i: number, isEnd: boolean) => {
    if (isEnd) onRange(Math.min(first, i), i);
    else onRange(i, Math.max(last, i));
  };
  return (
    <div class="cs-strip-wrap">
      <div class="cs-strip" role="group" aria-label={t("frames the layer uses")}>
        {Array.from({ length: count }, (_, i) => <button key={i} type="button"
            class={"cs-frame" + (i >= first && i <= last ? " on" : "")}
            title={t("frame {n} — click: start here · shift-click: end here", { n: i + 1 })}
            onClick={(e) => pick(i, e.shiftKey)} onContextMenu={(e) => { e.preventDefault(); pick(i, true); }}>
          <img src={api.compose.layerUrl(set, i)} alt="" loading="lazy" draggable={false} />
          <span class="tl-num">{i + 1}</span>
        </button>)}
      </div>
      <div class="cs-strip-foot">
        <span class="count">{t("frames {first}–{last} of {count}", { first: first + 1, last: last + 1, count })}</span>
        <button type="button" class="btn text small" disabled={first === 0 && last === count - 1} onClick={() => onRange(0, count - 1)}>{t("all")}</button>
      </div>
    </div>
  );
}
