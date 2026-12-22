// A clip as one band of small pictures, the stretch of it in use between two ends that drag: the
// frames outside are shaded, and marks stand at the frames chosen. What the stretch is for is the
// caller's (the pick page picks from it).
//
//   <FilmBand label={t("the frames picked from")} count={107} first={38} last={61} marks={picks}
//     srcOf={(i) => api.pick.thumbUrl(i, 96)} onRange={(first, last) => …} />

import type { JSX, TargetedPointerEvent } from "preact";
import { useRef } from "../../vendor/hooks.module.js";
import { SeekSlider, seekKey } from "../../shared/play_controls.js";
import { Thumb } from "../../shared/thumb.js";
import { clamp } from "../../lib/format.js";
import { t } from "../../lib/i18n.js";

// Pictures drawn at most: a long clip shows every third or tenth of its frames.
const TILES = 36;

type End = "first" | "last";
type FilmBandProps = {
  label: string;
  count: number; // frames in the clip
  first: number; // the stretch, both ends in it
  last: number;
  marks: number[];
  srcOf: (index: number) => string;
  onRange: (first: number, last: number) => void;
};

// The frames drawn, spread evenly over the clip.
function tilesOf(count: number): number[] {
  const drawn = Math.min(TILES, count);
  return Array.from({ length: drawn }, (_, at) => Math.floor(((at + 0.5) * count) / drawn));
}

// One end put at a frame: it stays inside the clip and never passes the other.
function rangeWith(end: End, frame: number, { count, first, last }: FilmBandProps): [number, number] {
  return end === "first" ? [clamp(frame, 0, last), last] : [first, clamp(frame, first, count - 1)];
}

// A press on an end drags it until it is let go.
function useEndDrag(props: FilmBandProps) {
  const dragging = useRef<End | null>(null);
  const down = (event: TargetedPointerEvent<HTMLDivElement>) => {
    const end = (event.target as HTMLElement).closest<HTMLElement>("[data-end]"); // a press lands on an element
    if (!end) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    dragging.current = end.dataset.end as End; // BandEnd writes it
  };
  const move = (event: TargetedPointerEvent<HTMLDivElement>) => {
    if (!dragging.current || !(event.buttons & 1)) return;
    const box = event.currentTarget.getBoundingClientRect();
    const edge = Math.round(((event.clientX - box.left) / box.width) * props.count);
    props.onRange(...rangeWith(dragging.current, dragging.current === "first" ? edge : edge - 1, props));
  };
  return { onPointerDown: down, onPointerMove: move, onPointerUp: () => { dragging.current = null; } };
}

function BandEnd({ end, band }: { end: End; band: FilmBandProps }): JSX.Element {
  const { count, first, last } = band;
  const at = end === "first" ? first : last;
  const edge = end === "first" ? first : last + 1;
  return (
    <span class="film-band-end" data-end={end} style={`left: ${(edge / count) * 100}%`}>
      <SeekSlider className="clip-end" label={end === "first" ? t("range start") : t("range end")}
        valueText={t("frame {n} of {count}", { n: at + 1, count })}
        min={end === "first" ? 1 : first + 1} max={end === "first" ? last + 1 : count} now={at + 1}
        onKey={(key) => seekKey(key, at, count - 1, 1)}
        onGoFraction={(fraction) => band.onRange(...rangeWith(end, Math.round(fraction * (count - 1)), band))} />
    </span>
  );
}

export function FilmBand(props: FilmBandProps): JSX.Element {
  const { label, count, first, last, marks, srcOf } = props;
  const percent = (edge: number) => `${(edge / count) * 100}%`;
  return (
    <div class="film-band" role="group" aria-label={label} {...useEndDrag(props)}>
      {tilesOf(count).map((i) => <Thumb key={i} src={srcOf(i)} lazy={false} draggable={false} />)}
      <span class="clip-out" style={`left: 0; width: ${percent(first)}`}></span>
      <span class="clip-out" style={`left: ${percent(last + 1)}; right: 0`}></span>
      {marks.map((i) => <span key={"mark" + i} class="clip-playhead" style={`left: ${percent(i + 0.5)}`}></span>)}
      <BandEnd end="first" band={props} />
      <BandEnd end="last" band={props} />
    </div>
  );
}
