// What a dialog says when the pipeline it runs is missing, and where pipelines are imported
// (game › pipelines): one sentence and one link for each kind, so no dialog words its own. And the
// edit pipeline's field, the dialogs that edit a picture or a frame draw alike.

import type { JSX } from "preact";
import { EmptyState, GoTo } from "../ui/empty.js";
import { SelectBox } from "../ui/select.js";
import { Captioned } from "../ui/fields.js";
import { editPipelineChoices } from "./edit_render.js";
import type { Workflow } from "./pipelines_model.js";
import { t } from "../lib/i18n.js";

// The game place's pipelines tab, where a ComfyUI workflow is imported.
export const PIPELINES_HREF = "#/game?tab=pipelines";

// The way to the pipelines tab, as a needs' action.
export function GoToPipelines(): JSX.Element {
  return <GoTo href={PIPELINES_HREF}>{t("pipelines")}</GoTo>;
}

// No pipeline that takes a picture: what to import, and where.
export function NoEditPipeline(): JSX.Element {
  return <EmptyState inline needs title={t("needs a pipeline that takes a picture")}
    action={<GoToPipelines />}>{t("Import an edit workflow, one with a Load Image node, like Qwen-Image edit.")}</EmptyState>;
}

// Why something that describes pictures cannot run: no describe pipeline is set up. For a
// button's title or a hint; NoDescribePipeline is the note with the way there.
export const noDescribePipeline = (): string =>
  t("no describe pipeline is set up; import one with a Generate Text node under game › pipelines");

// The note over a describe dialog that has no pipeline to run.
export function NoDescribePipeline(): JSX.Element {
  return <p class="note-warn" role="alert">{noDescribePipeline()} <GoToPipelines /></p>;
}

type EditPipelineFieldProps = { workflows: Workflow[] | null; workflow: string; onWorkflow: (ref: string) => void };

// The edit pipeline to run, each saying how many pictures it takes (`workflows` those that can
// edit, null while read), or what is needed when none can.
export function EditPipelineField({ workflows, workflow, onWorkflow }: EditPipelineFieldProps): JSX.Element {
  if (workflows && !workflows.length) return <NoEditPipeline />;
  return <Captioned label={t("pipeline")}><SelectBox label={t("pipeline")} value={workflow}
    options={editPipelineChoices(workflows || [])} onChange={(event) => onWorkflow(event.currentTarget.value)} /></Captioned>;
}
