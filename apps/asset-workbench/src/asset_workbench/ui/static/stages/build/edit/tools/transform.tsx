// The transform tool (canvas 2026-10-30, 11A): flip across, flip down and the quarter turns at once
// from its options bar, and a free turn by any angle, typed or dragged round the box on the canvas
// (shift: 15 degree steps), previewed until Enter applies it or Esc drops it. The work is
// transforming.ts's, reached through `ctx.transform`; its keys are the edit scope's, heard with any
// tool in hand.

import type { ComponentType, JSX } from "preact";
import { t, tw, w } from "../../../../lib/i18n.js";
import { keyOf, withKey } from "../../../../lib/keymap.js";
import { IconFlipAcross, IconFlipDown, IconRotate, IconTurnLeft, IconTurnRight } from "../../../../ui/icons.js";
import type { IconProps } from "../../../../ui/icons.js";
import { IconButton } from "../../../../ui/icon_button.js";
import { SPECS, MAX_ANGLE } from "../model/transform.js";
import type { Spec } from "../model/transform.js";
import { Pills } from "../pills.js";
import { NumberField } from "../../../../ui/fields.js";
import type { TransformSettings } from "../settings.js";
import type { Tool, ToolOptionsProps, TransformBar } from "./types.js";
import { inWords } from "../anchors.js";
import { EDGES, TURN_PIXELS } from "../transforming.js";

// The quick ones, as the options bar draws them: [spec, the edit scope's action, its icon, its words].
const QUICK: [Spec, string, ComponentType<IconProps>, string][] = [
  [SPECS.flipX, "flipAcross", IconFlipAcross, w("flip across")],
  [SPECS.flipY, "flipDown", IconFlipDown, w("flip down")],
  [SPECS.left, "turnLeft", IconTurnLeft, w("turn left 90°")],
  [SPECS.right, "turnRight", IconTurnRight, w("turn right 90°")],
];

function QuickButtons({ transform }: { transform: TransformBar }): JSX.Element {
  return (
    <>
      {QUICK.map(([spec, id, Icon, words]) => <IconButton key={id} icon={Icon} label={tw(words)} hint={withKey(tw(words), keyOf("edit", id))}
        onClick={() => transform.run(spec)} />)}
    </>
  );
}

// The free angle, typed: Enter applies it, Escape drops it.
function AngleField({ transform }: { transform: TransformBar }): JSX.Element {
  const handleKeyDown = (e: KeyboardEvent) => {
    if (e.key !== "Escape") return;
    e.preventDefault();
    e.stopPropagation();
    transform.cancel();
  };
  return (
    <>
      <form class="option transform-angle" onSubmit={(e) => { e.preventDefault(); transform.apply(); }} onKeyDown={handleKeyDown}>
        <NumberField label={t("angle")} value={transform.text} min={-MAX_ANGLE} max={MAX_ANGLE} step="1" unit="°"
          onInput={(e) => transform.setText(e.currentTarget.value)} />
      </form>
      {transform.pending && (
        <>
          <button type="button" class="btn filled small" onClick={transform.apply}>{t("apply")}</button>
          <button type="button" class="btn text small" onClick={transform.cancel}>{t("cancel")}</button>
        </>
      )}
    </>
  );
}

// `transform` is index.tsx's: the angle typed or dragged (`text`, setText), run(spec),
// apply(), cancel(), `pending`. What it turns is the page's: the selection when this frame has one,
// else the frames the panel's *work on* says.
function TransformOptions({ settings, setSettings, transform }: ToolOptionsProps): JSX.Element | null {
  if (!transform) return null;
  const knobs = settings.transform;
  const set = (patch: Partial<TransformSettings>) => setSettings({ transform: patch });
  return (
    <>
      <QuickButtons transform={transform} />
      <span class="vsep"></span>
      <AngleField transform={transform} />
      <span class="option-label">{t("edges")}</span>
      <Pills value={knobs.edges} options={inWords(EDGES)} onPick={(edges) => set({ edges })} />
      <span class="option-label">{t("pixels")}</span>
      <Pills value={knobs.pixels} options={inWords(TURN_PIXELS)} onPick={(pixels) => set({ pixels })} />
    </>
  );
}

const transform: Tool = {
  id: "transform",
  label: w("transform"),
  Icon: IconRotate,
  hint: w("transform: drag to turn, type an angle or press a button"),
  viewClass: "transforming",
  Options: TransformOptions,
  // A drag anywhere turns about the box's middle, from the angle it had.
  down(ctx, event, p) {
    const turn = ctx.transform;
    const c = turn.centre();
    if (!c) return null;
    const start = Math.atan2(p.y - c.y, p.x - c.x);
    const base = turn.angle();
    ctx.view.capture(event);
    return {
      move(sample) {
        const q = ctx.view.pixelAt(sample);
        let angle = base + ((Math.atan2(q.y - c.y, q.x - c.x) - start) * 180) / Math.PI;
        if (sample.shiftKey) angle = Math.round(angle / 15) * 15;
        turn.setAngle(angle);
      },
      end() {},
    };
  },
  onKey(ctx, event, key) {
    if (!ctx.transform.pending()) return false;
    if (key === "enter") {
      event.preventDefault();
      ctx.transform.apply();
      return true;
    }
    if (key === "escape") {
      event.preventDefault();
      ctx.transform.cancel();
      return true;
    }
    return false;
  },
};

export default transform;
