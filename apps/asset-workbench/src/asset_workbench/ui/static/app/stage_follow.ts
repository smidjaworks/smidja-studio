// What follows the step shown: the chosen pipeline's kind for the stepper's note, and the step
// each half was last on, so generate and compose on the rail go back to it.

import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { halfOf } from "./steps.js";
import type { ShellCore } from "./core.js";

// The chosen pipeline's kind, for the icon on its stepper note. Looked up again when the
// choice changes or anything is saved (a kind set by hand in the pipeline dialog bumps).
export function usePipelineKind(core: ShellCore): string | null {
  const { studio, version } = core.projects;
  const { activePipeline } = core.pipelines;
  const [kind, setKind] = useState<string | null>(null);
  useEffect(() => {
    if (!studio || !activePipeline) { setKind(null); return; }
    api.generate.workflows()
      .then((answer) => setKind(answer.workflows.find((flow) => flow.ref === activePipeline || flow.name === activePipeline)?.type ?? null))
      .catch(() => setKind(null));
  }, [studio && studio.folder, activePipeline, version]);
  return kind;
}

export function useLastStep(core: ShellCore): void {
  const { activeId, lastStep } = core;
  const { stage } = core.steps;
  useEffect(() => {
    const half = halfOf(stage);
    if (activeId && half && stage) lastStep.current[activeId] = { ...lastStep.current[activeId], [half]: stage };
  }, [activeId, stage]);
}
