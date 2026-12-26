// Which pipelines an edit dialog offers (edit_pictures.tsx, rotate_dialog.tsx, frame_edit.tsx):
// every workflow the workbench knows, and the remembered choice among those that fit, the first
// that fits when the remembered one does not; and the pictures the chosen one takes. Every read
// of the workflows is `useWorkflowList`, here too: the pipelines table and its dialog, the
// pipeline step, generate's tabs, the catalog's directions; and what ComfyUI lacks to run them
// (`useCompat`), for the table and the dialog.

import { useEffect } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import type { AnswerState } from "../lib/hooks.js";
import { usePref } from "../lib/prefs.js";
import { useBanner } from "../ui/banner.js";
import type { Compat, Workflow } from "./pipelines_model.js";

type SourceField = Schema<"SourceField">;
const NO_SLOTS: SourceField[] = [];

// `deps` read the list again when they change; nothing is read while `when` is false; a failure is
// the banner's unless `onError` hears it; `empty` is the list then (see useAnswer).
type WorkflowListOptions = { when?: boolean; onError?: (error: Error) => void; empty?: Workflow[] };

// Every workflow the workbench knows, null until read, with its setter (a page that imports or
// removes one takes the server's new list) and `reload`.
export function useWorkflowList(deps: ReadonlyArray<unknown> = [], { when = true, onError, empty }: WorkflowListOptions = {}): AnswerState<Workflow[]> {
  const showBanner = useBanner();
  return useAnswer(() => (when ? api.generate.workflows().then((answer) => answer.workflows) : null), [when, ...deps],
    { empty, onError: onError ?? ((error) => showBanner.error(error)) });
}

// What ComfyUI could not be asked: every workflow then reads as unchecked, not as lacking.
const UNCHECKED: Compat = { live: false, missing: {} };

// What the ComfyUI of each workflow lacks to run it, null until asked; asked again when one is added,
// removed or runs elsewhere, and not while the list is null (not read yet).
export function useCompat(workflows: Workflow[] | null): Compat | null {
  const placed = workflows && workflows.map((workflow) => workflow.host ?? "").join();
  const [compat] = useAnswer<Compat>(() => (placed === null ? null : api.generate.compat().catch(() => UNCHECKED)), [placed]);
  return compat;
}

// Every workflow, null until read and empty when reading them failed (the banner says why).
export function useWorkflows(): Workflow[] | null {
  const [workflows] = useWorkflowList([], { empty: [] });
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

export type EditPipeline = {
  workflows: Workflow[] | null; workflow: string; setWorkflow: (ref: string) => void; slots: SourceField[];
};

// An edit's pipeline: those that `fits` (null while read), the one remembered under `key`, and
// the pictures it takes (none while read, or when reading them failed: the banner says why).
export function useEditPipeline(key: string, fits: (workflow: Workflow) => boolean): EditPipeline {
  const showBanner = useBanner();
  const workflows = useWorkflows();
  const [workflow, setWorkflow] = useWorkflowPref(key, workflows, fits);
  const [slots] = useAnswer(() => (workflow ? api.generate.sources(workflow).then((answer) => answer.sources) : null), [workflow],
    { initial: NO_SLOTS, empty: NO_SLOTS, onError: (error) => showBanner.error(error) });
  return { workflows: workflows && workflows.filter(fits), workflow, setWorkflow, slots: slots || NO_SLOTS };
}
