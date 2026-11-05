// The character's height in every frame of a set, as a chart: edit's character section and the
// normalise dialog read it. A chart, so it is drawn as an svg of its own (ui/icons.js is icons).

import type { JSX } from "preact";
import { t } from "../../lib/i18n.js";

type HeightBarsProps = {
  frames: { height: number; off: boolean }[];
  median: number;
  flag: number;
  active?: number | null;
  onPick?: ((index: number) => void) | null;
  height?: number;
  label?: string;
};

// The chart's width in its own units; it is drawn 100% wide.
const WIDTH = 267;

// One bar per frame, as tall as the character in it, against the set's median
// (dashed) and the band a frame may drift in. A frame past the band is amber;
// `active` outlines one. `frames` is the survey's frames: [{height, off}].
export function HeightBars({ frames, median, flag, active, onPick, height = 64, label = t("character height of each frame against the set median") }: HeightBarsProps): JSX.Element {
  const floor = height - 3.5;
  const top = 4;
  const most = Math.max(median, ...frames.map((f) => f.height), 1);
  const scale = (floor - top) / most;
  const slot = WIDTH / Math.max(frames.length, 1);
  const bar = Math.min(30, slot * 0.7);
  const y = (barHeight: number) => floor - barHeight * scale;
  const band = (median * flag) / 100;
  return (
    <svg class="height-bars" width="100%" viewBox={`0 0 ${WIDTH} ${height}`} role="img" aria-label={label}>
      <rect x="0" y={y(median + band)} width={WIDTH} height={2 * band * scale} class="hb-band" />
      <line x1="0" y1={y(median)} x2={WIDTH} y2={y(median)} class="hb-median" />
      <line x1="0" y1={floor} x2={WIDTH} y2={floor} class="hb-floor" />
      {frames.map((f, i) => {
        const x = i * slot + (slot - bar) / 2;
        return <g key={i} class={"hb-bar" + (f.off ? " off" : "") + (onPick ? " pick" : "")}
                  onClick={onPick ? () => onPick(i) : undefined}>
          <title>{`frame ${i + 1} · ${f.height} px`}</title>
          <rect x={x} y={y(f.height)} width={bar} height={Math.max(f.height * scale, 0)} />
          <rect x={i * slot} y="0" width={slot} height={height} class="hb-hit" />
          {i === active && <rect x={x - 1.5} y={y(f.height) - 1.5} width={bar + 3} height={f.height * scale + 3} class="hb-active" />}
        </g>;
      })}
    </svg>
  );
}
