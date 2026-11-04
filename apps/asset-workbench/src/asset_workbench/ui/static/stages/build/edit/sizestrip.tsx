// The set's character heights, on the filmstrip: one bar per frame against the median and the band
// a frame may drift in, how many are off, and the way to a new set at one height. It is a picture
// of the strip under it, so it sits on top of the strip. The knobs (target, anchor, flag) live in
// the normalise dialog. Turned off, for a set that holds an item or a tile and no character, it
// folds to one line and nothing is measured.

import type { JSX } from "preact";
import { Loading } from "../../../ui/empty.js";
import { Check } from "../../../ui/toggles.js";
import { HeightBars } from "../height_bars.js";
import { checkedOf } from "./inputs.js";
import type { Survey } from "./live.js";

type SizeStripProps = {
  measure: boolean;
  onMeasure: (measure: boolean) => void;
  survey: Survey | null;
  active: number;
  onPick: (index: number) => void;
  guides: boolean;
  onGuides: (guides: boolean) => void;
  canNormalise: boolean;
  busy: boolean;
  onNormalise: () => void;
  onReport: () => void;
};

function SizeStripOff({ onMeasure }: Pick<SizeStripProps, "onMeasure">): JSX.Element {
  return (
    <div class="size-strip off">
      <Check label="measure character size" checked={false} onChange={() => onMeasure(true)}
        title="this set holds an item, not a character; nothing is measured while it is off" />
      <span class="hint">off for this set</span>
    </div>
  );
}

type HeightsProps = { survey: Survey; active: number; onPick: (index: number) => void };

// The median, how many frames are off it, and a bar per frame.
function Heights({ survey, active, onPick }: HeightsProps): JSX.Element {
  const off = survey.flagged.length;
  return (
    <>
      <span class="size-chip">median {survey.median} px</span>
      <span class={"size-chip" + (off ? " warn" : "")}>{off ? `${off} of ${survey.frames.length} off size` : "even"}</span>
      <div class="size-bars"><HeightBars frames={survey.frames} median={survey.median} flag={survey.flag}
        active={active} onPick={onPick} height={28} /></div>
    </>
  );
}

export function SizeStrip({ measure, onMeasure, survey, active, onPick, guides, onGuides, canNormalise, busy, onNormalise, onReport }: SizeStripProps): JSX.Element {
  if (!measure) return <SizeStripOff onMeasure={onMeasure} />;
  const off = survey ? survey.flagged.length : 0;
  return (
    <div class={"size-strip" + (off ? " warn" : "")}>
      <span class="cap">character height</span>
      {survey ? <Heights survey={survey} active={active} onPick={onPick} /> : <Loading inline>measuring the frames…</Loading>}
      <span class="grow"></span>
      <Check label="guides" checked={guides} onChange={(e) => onGuides(checkedOf(e))}
        title="draw the median, the foot line and this frame's box over the picture" />
      <Check label="measure" checked={true} onChange={() => onMeasure(false)}
        title="turn off for a set that holds an item or a tile, not a character" />
      <button type="button" class="btn text small" disabled={!survey} onClick={onReport} title="copy the sizes as a table">report…</button>
      {canNormalise &&
        <button type="button" class="btn tonal small" disabled={busy || !survey} onClick={onNormalise}
          title="the target, the anchor and a new set with every frame at one height">normalise…</button>}
    </div>
  );
}
