// The transform tool (canvas 2026-10-30, 11A): flip across, flip down and the quarter turns at once
// from its options bar, and a free turn by any angle, typed or dragged round the box on the canvas
// (shift: 15 degree steps), previewed until Enter applies it or Esc drops it. The work is
// transforming.ts's, reached through `ctx.transform`; its keys are the edit scope's, heard with any
// tool in hand.

import type { JSX } from "preact";
import { t, tn, w } from "../../../../lib/i18n.js";
import { keyOf } from "../../../../lib/keymap.js";
import { IconRotate } from "../../../../ui/icons.js";
import { SPECS } from "../model/transform.js";
import type { Spec } from "../model/transform.js";
import { Pills } from "../pills.js";
import { NumberField } from "../../../../ui/fields.js";
import type { TransformSettings } from "../settings.js";
import type { Tool, ToolOptionsProps, TransformBar } from "./types.js";

// The quick ones, as the options bar draws them: [spec, the edit scope's action].
const QUICK: [Spec, string][] = [
  [SPECS.flipX, "flipAcross"],
  [SPECS.flipY, "flipDown"],
  [SPECS.left, "turnLeft"],
  [SPECS.right, "turnRight"],
];

function QuickButtons({ transform }: { transform: TransformBar }): JSX.Element {
  const words: Record<string, string> = {
    flipAcross: t("flip across"),
    flipDown: t("flip down"),
    turnLeft: t("turn left 90°"),
    turnRight: t("turn right 90°"),
  };
  return (
    <>
      {QUICK.map(([spec, id]) => (
        <button type="button" key={id} class="btn tonal small"
          title={`${words[id]} (${keyOf("edit", id)})`} onClick={() => transform.run(spec)}>{words[id]}</button>
      ))}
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
        <NumberField label={t("angle")} value={transform.text} min="-360" max="360" step="1" unit="°"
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

// `transform` is index.tsx's: the angle typed or dragged (`text`, setText), `count` (this frame and
// the checked), run(spec), apply(), cancel(), `pending`.
function TransformOptions({ settings, setSettings, transform }: ToolOptionsProps): JSX.Element | null {
  if (!transform) return null;
  const knobs = settings.transform;
  const here = transform.count > 1 ? tn(transform.count, "{n} frame", "{n} frames") : t("this frame");
  const set = (patch: Partial<TransformSettings>) => setSettings({ transform: patch });
  return (
    <>
      <QuickButtons transform={transform} />
      <span class="vsep"></span>
      <AngleField transform={transform} />
      <span class="option-label">{t("edges")}</span>
      <Pills value={knobs.edges} options={[["grow", t("grow canvas")], ["crop", t("crop")]]} onPick={(edges) => set({ edges })} />
      <span class="option-label">{t("pixels")}</span>
      <Pills value={knobs.pixels} options={[["nearest", t("nearest")], ["smooth", t("smooth")]]} onPick={(pixels) => set({ pixels })} />
      <span class="option-label">{t("apply to")}</span>
      <Pills value={knobs.on} options={[["frame", here], ["selection", t("selection")], ["every", t("every frame")]]}
        onPick={(on) => set({ on })} />
    </>
  );
}

const transform: Tool = {
  id: "transform",
  label: w("transform"),
  Icon: IconRotate,
  hint: w("drag to turn freely (shift: 15° steps) · enter applies · esc cancels"),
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
