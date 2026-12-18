// The three round brushes: restore, eraser and colour. They differ in what a
// stamp does to a pixel and in which layer it lands on; the stroke is the same.

import type { JSX } from "preact";
import { IconBrush, IconEraser, IconPalette } from "../../../../ui/icons.js";
import { BRUSH_ROLES, brushFor, inside, stamp } from "./paint.js";
import { Swatch } from "./options.js";
import { Check, checkedOf } from "../../../../ui/toggles.js";
import { Slider } from "../../../../ui/slider.js";
import { numberOf } from "../inputs.js";
import type { Session } from "../model/session.js";
import type { Point } from "../model/types.js";
import type { Tool, ToolCtx, ToolOptionsProps } from "./types.js";
import { t, tw, w } from "../../../../lib/i18n.js";

type Stroke = { last: Point | null; session: Session };

const pressureOf = (ctx: ToolCtx, event: PointerEvent): number =>
  ctx.settings.get().pressure && event.pointerType === "pen" && event.pressure > 0 ? event.pressure : 1;

// Stamps from where the stroke was to `p`, close enough together to leave no gap.
function stampTo(ctx: ToolCtx, stroke: Stroke, p: Point, pressure: number): void {
  const set = ctx.settings.get();
  const radius = Math.max(0.5, set.size / 2);
  const hardness = set.hardness / 100;
  const strength = (set.opacity / 100) * pressure;
  const cx = Math.floor(p.x) + 0.5;
  const cy = Math.floor(p.y) + 0.5;
  const from = stroke.last || { x: cx, y: cy };
  const dist = Math.hypot(cx - from.x, cy - from.y);
  const steps = stroke.last ? Math.max(1, Math.ceil(dist / Math.max(0.5, radius / 2))) : 0;
  for (let k = 0; k <= steps; k++) {
    const along = steps ? k / steps : 1;
    const x = from.x + (cx - from.x) * along;
    const y = from.y + (cy - from.y) * along;
    for (const target of stroke.session.targets) {
      stroke.session.touched(target, stamp(target.frame, x, y, radius, hardness, strength, target.apply!)); // set as the stroke began
    }
  }
  stroke.last = { x: cx, y: cy };
}

function BrushOptions({ tool, settings, setSettings, palette, sample }: ToolOptionsProps): JSX.Element {
  return (
    <>
      <Slider layout="option" label={t("size")} min="1" max="200" value={settings.size}
        onInput={(e: Event) => setSettings({ size: numberOf(e) })} />
      <Slider layout="option" label={t("hardness")} min="0" max="100" value={settings.hardness} unit="%"
        onInput={(e: Event) => setSettings({ hardness: numberOf(e) })} />
      <Slider layout="option" label={t("opacity")} min="1" max="100" value={settings.opacity} unit="%"
        onInput={(e: Event) => setSettings({ opacity: numberOf(e) })} />
      {tool.action === "paint" && <Swatch settings={settings} setSettings={setSettings} palette={palette} sample={sample} />}
      <span class="vsep"></span>
      <Check label={t("pen pressure")} checked={settings.pressure}
        onChange={(e) => setSettings({ pressure: checkedOf(e) })} />
    </>
  );
}

type BrushSpec = Pick<Tool, "id" | "label" | "Icon" | "hint" | "sep" | "alt"> & { action: string; stroke: string };

// `action` is what a stamp does (see paint.ts `brushFor`); `stroke` names a stroke in the history.
// The colour brush changes the paint only; the eraser and the restore brush the cut and the paint.
function brush({ action, stroke: strokeLabel, ...rest }: BrushSpec): Tool {
  return {
    ...rest,
    action,
    cursor: "brush",
    cursorSide: (settings) => settings.size,
    Options: BrushOptions,
    down(ctx, event, p) {
      const colour = ctx.settings.get().colour;
      const session = ctx.doc.edit(ctx.doc.targets(), BRUSH_ROLES[action]);
      for (const target of session.targets) {
        target.apply = inside(target.frame, brushFor(target.frame, target.layers, action, colour));
      }
      const stroke: Stroke = { last: null, session };
      ctx.view.capture(event);
      stampTo(ctx, stroke, p, pressureOf(ctx, event));
      return {
        coalesced: true,
        move: (sample) => stampTo(ctx, stroke, ctx.view.pixelAt(sample), pressureOf(ctx, sample)),
        end: () => ctx.doc.commit(session, tw(strokeLabel)),
      };
    },
  };
}

export const restore = brush({
  id: "restore", label: w("restore brush"), Icon: IconBrush, sep: true,
  hint: w("paint to bring back the original pixels · [ ] resize"),
  action: "restore", stroke: w("restore brush"),
});

export const eraser = brush({
  id: "eraser", label: w("eraser"), Icon: IconEraser, alt: "restore",
  hint: w("paint to erase · [ ] resize · alt restores"),
  action: "erase", stroke: w("eraser stroke"),
});

export const colour = brush({
  id: "colour", label: w("colour brush"), Icon: IconPalette, alt: "picker",
  hint: w("paint a colour · [ ] resize · alt picks a colour"),
  action: "paint", stroke: w("colour brush"),
});
