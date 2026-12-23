// The step each half was last on, so generate and the frames' places on the rail go back to it.

import { useEffect } from "../vendor/hooks.module.js";
import { halfOf } from "./steps.js";
import type { ShellCore } from "./core.js";

export function useLastStep(core: ShellCore): void {
  const { activeId, lastStep } = core;
  const { stage } = core.steps;
  useEffect(() => {
    const half = halfOf(stage);
    if (activeId && half && stage) lastStep.current[activeId] = { ...lastStep.current[activeId], [half]: stage };
  }, [activeId, stage]);
}
