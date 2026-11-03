// Which pipelines an edit dialog offers (edit_pictures.tsx, rotate_dialog.tsx): every workflow
// the workbench knows, and the remembered choice among those that fit, the first that fits when
// the remembered one does not.

import { useEffect } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { usePref } from "../lib/prefs.js";
import { useBanner } from "../ui/banner.js";
import type { Workflow } from "./pipelines_model.js";

// Every workflow, null until read and empty when reading them failed (the banner says why).
export function useWorkflows(): Workflow[] | null {
  const showBanner = useBanner();
  const [workflows] = useAnswer(() => api.generate.workflows().then((answer) => answer.workflows), [],
    { empty: [], onError: (error) => showBanner.error(error) });
  return workflows;
}

// The pipeline remembered under `key`, moved to the first of `workflows` that `fits` once they
// are read, when the remembered one is not among them.
export function useWorkflowPref(key: string, workflows: Workflow[] | null, fits: (workflow: Workflow) => boolean) {
  const [workflow, setWorkflow] = usePref(key, "");
  useEffect(() => {
    const fitting = (workflows || []).filter(fits);
    if (fitting.length && !fitting.some((one) => one.ref === workflow)) setWorkflow(fitting[0].ref);
  }, [workflows]);
  return [workflow, setWorkflow] as const;
}
