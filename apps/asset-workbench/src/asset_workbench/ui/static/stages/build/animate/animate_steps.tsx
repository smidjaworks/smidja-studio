// Each step plays (build places rethink canvas 2026-11-17, SheetAnim): under *what plays*, a row
// per played position, its picture and how long it plays, held ones marked. The scene's timeline
// rows, moved here. A click on a step's ms puts the playhead there (the hold row then says that
// step); shift-click picks several, so one number holds them all. What is held is the holds knob
// (`6=280`, by the frame's place among the animation's frames), never a list of its own.

import type { JSX } from "preact";
import { useEffect, useRef } from "../../../vendor/hooks.module.js";
import { heldAt } from "./animate_model.js";
import type { Plan } from "./animate_model.js";
import { t } from "../../../lib/i18n.js";

type StepTimesProps = {
  plan: Plan;
  base: number[];
  holds: string;
  position: number;
  // Played positions chosen with shift-click, beside the one in view.
  chosen: number[];
  onStep: (position: number, add: boolean) => void;
  thumbOf: (frame: number) => string;
};

// The frame's place among the animation's frames, which the holds knob counts by.
export const placeOf = (plan: Plan, base: number[], position: number): number => base.indexOf(plan.order[position]);

export function StepTimes({ plan, base, holds, position, chosen, onStep, thumbOf }: StepTimesProps): JSX.Element {
  const gridRef = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    const now = gridRef.current && gridRef.current.querySelector(".tl-base.now");
    if (now) now.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [position]);
  const steps = plan.order.map((_, p) => p);
  const ms = plan.durations ?? plan.effective;
  const columns = `grid-template-columns: repeat(${steps.length}, minmax(48px, 1fr))`;
  const isOn = (p: number) => p === position || chosen.includes(p);
  const isHeld = (p: number) => heldAt(holds, placeOf(plan, base, p)) !== null;
  const click = (p: number) => (event: MouseEvent) => onStep(p, event.shiftKey);
  return (
    <div class="tl" ref={gridRef} role="group" aria-label={t("how long each step plays")}>
      <div class="tl-row" style={columns}>
        {steps.map((p) => <button key={p} type="button" class={"tl-base tile" + (isOn(p) ? " now" : "")}
          title={t("step {n} · frame {frame}", { n: p + 1, frame: plan.order[p] + 1 })} onClick={click(p)}>
          <img loading="lazy" draggable={false} alt={t("frame {n}", { n: plan.order[p] + 1 })} src={thumbOf(plan.order[p])} />
          <span class="tl-num">{plan.order[p] + 1}</span>
        </button>)}
      </div>
      <div class="tl-row tl-ms" style={columns}>
        {steps.map((p) => <button key={p} type="button" class={"tl-hold" + (isHeld(p) ? " on" : "") + (isOn(p) ? " now" : "")}
          aria-pressed={isOn(p)} title={t("step {n} plays {ms} ms · shift-click picks several", { n: p + 1, ms: ms[p] })}
          onClick={click(p)}>{ms[p]} ms</button>)}
      </div>
    </div>
  );
}
