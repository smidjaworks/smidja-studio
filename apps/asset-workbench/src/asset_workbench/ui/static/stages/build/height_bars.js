"use strict";

// The character's height in every frame of a set, as a chart: edit's character section and the
// normalise dialog read it. A chart, so it is drawn as an svg of its own (ui/icons.js is icons).

import { html } from "../../lib/html.js";

// One bar per frame, as tall as the character in it, against the set's median
// (dashed) and the band a frame may drift in. A frame past the band is amber;
// `active` outlines one. `frames` is the survey's frames: [{height, off}].
export function HeightBars({ frames, median, flag, active, onPick, height = 64, label = "character height of each frame against the set median" }) {
  const W = 267;
  const H = height;
  const floor = H - 3.5;
  const top = 4;
  const most = Math.max(median, ...frames.map((f) => f.height), 1);
  const scale = (floor - top) / most;
  const slot = W / Math.max(frames.length, 1);
  const bar = Math.min(30, slot * 0.7);
  const y = (height) => floor - height * scale;
  const band = (median * flag) / 100;
  return html`<svg class="height-bars" width="100%" viewBox=${`0 0 ${W} ${H}`} role="img" aria-label=${label}>
    <rect x="0" y=${y(median + band)} width=${W} height=${2 * band * scale} class="hb-band" />
    <line x1="0" y1=${y(median)} x2=${W} y2=${y(median)} class="hb-median" />
    <line x1="0" y1=${floor} x2=${W} y2=${floor} class="hb-floor" />
    ${frames.map((f, i) => {
      const x = i * slot + (slot - bar) / 2;
      return html`<g key=${i} class=${"hb-bar" + (f.off ? " off" : "") + (onPick ? " pick" : "")}
                     onClick=${onPick ? () => onPick(i) : undefined}>
        <title>${`frame ${i + 1} · ${f.height} px`}</title>
        <rect x=${x} y=${y(f.height)} width=${bar} height=${Math.max(f.height * scale, 0)} />
        <rect x=${i * slot} y="0" width=${slot} height=${H} class="hb-hit" />
        ${i === active && html`<rect x=${x - 1.5} y=${y(f.height) - 1.5} width=${bar + 3} height=${f.height * scale + 3} class="hb-active" />`}
      </g>`;
    })}
  </svg>`;
}
