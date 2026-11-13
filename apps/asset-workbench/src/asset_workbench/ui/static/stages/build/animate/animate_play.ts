// What animate's player plays: the plan's order at its effective durations, on lib/player.ts's
// loop. A loop until the game says (a run kept in three parts) goes round until "play the end",
// as the game will when it moves on; the pass it is on is said beside the Transport. How it is
// looked at (speed, zoom, onion skin, grid, behind: the view row) is remembered as `animate.view`.

import { useRef } from "../../../vendor/hooks.module.js";
import { usePlayer } from "../../../lib/player.js";
import { useViewChoices } from "../../../shared/anim_play.js";
import type { Plan, Run } from "./animate_model.js";
import { t } from "../../../lib/i18n.js";

export function useLoopPlayer(plan: Plan | null) {
  const order = plan ? plan.order : [];
  const durations = plan ? plan.effective : [];
  const parts = plan && plan.parts;
  const ending = useRef(false);
  const pass = useRef(1);
  const next = (i: number) => {
    if (parts && !ending.current && i === parts.start + parts.loop - 1) {
      pass.current += 1;
      return parts.start;
    }
    if (i + 1 >= order.length) {
      ending.current = false;
      pass.current = 1;
      return 0;
    }
    return i + 1;
  };
  const view = useViewChoices("animate.view");
  const player = usePlayer(order.length, (p) => durations[p], { next, speed: view.speed });
  const position = player.at;
  const at = Math.min(position, order.length - 1);
  return {
    order, parts, player, position, view,
    // The sheet frame showing now, -1 with nothing to play; and the one played before it.
    now: order.length ? order[at] : -1,
    before: order.length ? order[(at - 1 + order.length) % order.length] : -1,
    // A new plan plays from its start.
    restart: () => {
      ending.current = false;
      pass.current = 1;
      player.setAt(0);
    },
    // "play the end": leave the loop at the end of this pass.
    end: () => { ending.current = true; },
    // Where the playing frame is in its run: the loop's pass, or a run's pass of its times.
    hint: (runs: Run[]): string => {
      if (!plan || !order.length) return "";
      const p = Math.min(position, order.length - 1);
      if (parts && p >= parts.start && p < parts.start + parts.loop) {
        return t("in the loop · pass {n}", { n: pass.current }) + (ending.current ? t(" · the end next") : "");
      }
      const where = plan.passes && plan.passes[p];
      const run = where && runs[where[0]];
      return run && where ? t("frame {n} · pass {pass} of {times}", { n: order[p] + 1, pass: where[1], times: run.times }) : "";
    },
  };
}
