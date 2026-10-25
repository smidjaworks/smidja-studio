"use strict";

// The three round brushes: restore, eraser and colour. They differ in what a
// stamp does to a pixel and in which layer it lands on; the stroke is the same.

import { html } from "../../../html.js";
import { Check, Slider } from "../../../components.js";
import { IconBrush, IconEraser, IconPalette } from "../../../icons.js";
import { unionRect } from "../pixels.js";
import { recordPixels, recordStroke } from "../store.js";
import { brushFor, inside, stamp } from "./paint.js";
import { Swatch } from "./options.js";

const pressureOf = (ctx, event) =>
  ctx.live.current.settings.pressure && event.pointerType === "pen" && event.pressure > 0 ? event.pressure : 1;

// Stamps from where the stroke was to `p`, close enough together to leave no gap.
function stampTo(ctx, stroke, p, pressure) {
  const set = ctx.live.current.settings;
  const radius = Math.max(0.5, set.size / 2);
  const hardness = set.hardness / 100;
  const strength = (set.opacity / 100) * pressure;
  const cx = Math.floor(p.x) + 0.5;
  const cy = Math.floor(p.y) + 0.5;
  const from = stroke.last || { x: cx, y: cy };
  const dist = Math.hypot(cx - from.x, cy - from.y);
  const steps = stroke.last ? Math.max(1, Math.ceil(dist / Math.max(0.5, radius / 2))) : 0;
  for (let k = 0; k <= steps; k++) {
    const t = steps ? k / steps : 1;
    const x = from.x + (cx - from.x) * t;
    const y = from.y + (cy - from.y) * t;
    for (const target of stroke.targets) {
      const rect = stamp(target.frame, x, y, radius, hardness, strength, target.apply);
      if (rect) {
        target.rect = unionRect(target.rect, rect);
        ctx.drew(target.frame, rect);
      }
    }
  }
  stroke.last = { x: cx, y: cy };
}

function BrushOptions({ tool, settings, setSettings, palette, sample }) {
  return html`<${Slider} layout="option" label="size" min="1" max="200" value=${settings.size}
      onInput=${(e) => setSettings({ size: Number(e.currentTarget.value) })} />
    <${Slider} layout="option" label="hardness" min="0" max="100" value=${settings.hardness} unit="%"
      onInput=${(e) => setSettings({ hardness: Number(e.currentTarget.value) })} />
    <${Slider} layout="option" label="opacity" min="1" max="100" value=${settings.opacity} unit="%"
      onInput=${(e) => setSettings({ opacity: Number(e.currentTarget.value) })} />
    ${tool.action === "paint" && html`<${Swatch} settings=${settings} setSettings=${setSettings} palette=${palette} sample=${sample} />`}
    <span class="vsep"></span>
    <${Check} label="pen pressure" checked=${settings.pressure}
      onChange=${(e) => setSettings({ pressure: e.currentTarget.checked })} />`;
}

// `action` is what a stamp does (see paint.js `brushFor`); `stroke` names a stroke in the history.
// The colour brush changes the paint only; the eraser and the restore brush change both layers.
function brush({ action, stroke: strokeLabel, ...rest }) {
  const paintOnly = action === "paint";
  return {
    ...rest,
    action,
    cursor: "brush",
    cursorSide: (settings) => settings.size,
    Options: BrushOptions,
    down(ctx, event, p) {
      const colour = ctx.live.current.settings.colour;
      const stroke = {
        last: null,
        targets: ctx.targetFrames().map((f) => ({
          frame: f,
          before: paintOnly ? f.paint.slice() : { mask: f.mask.slice(), paint: f.paint.slice() },
          rect: null,
          apply: inside(f, brushFor(f, action, colour)),
        })),
      };
      ctx.capture(event);
      stampTo(ctx, stroke, p, pressureOf(ctx, event));
      return {
        coalesced: true,
        move: (sample) => stampTo(ctx, stroke, ctx.pixelAt(sample), pressureOf(ctx, sample)),
        end() {
          const changed = [];
          for (const target of stroke.targets) {
            if (!target.rect) continue;
            if (paintOnly) recordStroke(target.frame, strokeLabel, "paint", target.rect, target.before);
            else recordPixels(target.frame, strokeLabel, target.rect, target.before);
            changed.push(target.frame);
          }
          ctx.finishOps(changed);
        },
      };
    },
  };
}

export const restore = brush({
  id: "restore", label: "restore brush", Icon: IconBrush, key: "b", sep: true,
  hint: "paint to bring back the original pixels · [ ] resize",
  action: "restore", stroke: "restore brush",
});

export const eraser = brush({
  id: "eraser", label: "eraser", Icon: IconEraser, key: "e", alt: "restore",
  hint: "paint to erase · [ ] resize · alt restores",
  action: "erase", stroke: "eraser stroke",
});

export const colour = brush({
  id: "colour", label: "colour brush", Icon: IconPalette, key: "c", alt: "picker",
  hint: "paint a colour · [ ] resize · alt picks a colour",
  action: "paint", stroke: "colour brush",
});
