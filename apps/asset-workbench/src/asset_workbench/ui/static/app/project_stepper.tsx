// The open project's stepper: the steps of the half shown, which are done, the line under each,
// and, on the make half, generate's hand-off to the assets (what each says is stepper_model.ts's).

import type { JSX } from "preact";
import { t } from "../lib/i18n.js";
import { pipelineFileName } from "../lib/format.js";
import { PipelineIcon, kindOf } from "../shared/pipeline_kind.js";
import { Stepper } from "../panels/stepper.js";
import { MAKE_STEPS, halfOf, isBuildHalf, placeOfHalf } from "./steps.js";
import { attentionSteps, doneSteps, reviewHandoff, stepNotes } from "./stepper_model.js";
import type { Shell } from "./shell.js";

type PipelineNoteProps = { pipeline: string; kind: string | null };

// The pipeline step's line: the chosen pipeline's name, with its kind's icon once known.
function PipelineNote({ pipeline, kind }: PipelineNoteProps): JSX.Element {
  return (
    <span class="step-kind">{kind && <span class={"k-icon k-" + kindOf(kind)} title={t("{kind} pipeline", { kind: kindOf(kind) })}>
      <PipelineIcon type={kind} size="xs" /></span>}{pipelineFileName(pipeline)}</span>
  );
}

type ProjectStepperProps = { shell: Shell };

// Only make has a stepper: the frames places each open sets or sheets as tabs (set_tabs.tsx, sheet_tabs.tsx).
export function ProjectStepper({ shell }: ProjectStepperProps): JSX.Element | null {
  const { core, actions } = shell;
  const { studio, events } = core.projects;
  const { activePipeline } = core.pipelines;
  const half = halfOf(core.steps.stage);
  if (isBuildHalf(half)) return null;
  const done = doneSteps(studio, events, activePipeline);
  const notes = {
    ...stepNotes(studio, done),
    pipeline: activePipeline ? <PipelineNote pipeline={activePipeline} kind={shell.pipelineKind} /> : t("choose one"),
  };
  const handoff = reviewHandoff(shell.review.toReview, () => actions.visitAssets({ state: "to_review" }));
  return (
    <Stepper half={half || "make"} place={placeOfHalf(half || "make") as string /* each half is a place of the rail */} steps={MAKE_STEPS}
      active={core.steps.stage} done={done} disabled={shell.blocked} why={{}} notes={notes} attention={attentionSteps(studio)}
      handoff={handoff} onStep={(name: string) => core.steps.setStage(core.activeId, name)} />
  );
}
