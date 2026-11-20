// The "pipeline" caption and its chip, in the assets' filter bar and the pickers' scope bar alike:
// any pipeline, or the ones picked. Its list leads with "any pipeline"; each row is a pipeline's
// kind mark, its name (cut with … when long) and its count on the same line.

import type { JSX } from "preact";
import { SelectBox } from "../ui/select.js";
import { t } from "../lib/i18n.js";
import { useWorkflowList } from "./edit_workflows.js";
import { PipelineIcon, kindOf } from "./pipeline_kind.js";
import type { Workflow } from "./pipelines_model.js";

const NO_WORKFLOWS: Workflow[] = [];
const QUIET = () => {}; // a mark is a nicety: no banner when the list cannot be read

type KindByName = (name: string) => string;

// Each pipeline's kind by the name a render records (its file name, or its ref); unknown is an image.
function usePipelineKinds(): KindByName {
  const [workflows] = useWorkflowList([], { empty: NO_WORKFLOWS, onError: QUIET });
  return (name) => kindOf((workflows || NO_WORKFLOWS).find((one) => one.name === name || one.ref === name)?.type);
}

// A kind's mark in its colour.
function KindMark({ kind }: { kind: string }): JSX.Element {
  return <span class={"k-icon k-" + kind}><PipelineIcon type={kind} size="sm" /></span>;
}

type PipelinePickProps = {
  pipelines: ReadonlyArray<readonly [string, number]>; // [name, count], in the order listed
  total: number; // what "any pipeline" counts
  value: string[];
  onChange: (picked: string[]) => void;
};

export function PipelinePick({ pipelines, total, value, onChange }: PipelinePickProps): JSX.Element {
  const kindOfPipeline = usePipelineKinds();
  return <>
    <span class="hint">{t("pipeline")}</span>
    <SelectBox variant="chip" multiple searchable className="pipeline-pick" label={t("pipeline")} placeholder={t("any pipeline")}
      value={value}
      options={[
        { value: "", label: t("any pipeline"), desc: String(total) },
        ...pipelines.map(([name, count]) => ({ value: name, label: name, desc: String(count), icon: <KindMark kind={kindOfPipeline(name)} /> })),
      ]}
      // A multiple box answers an array of values, which InputHandler's event does not say.
      onChange={(event) => onChange(event.currentTarget.value as unknown as string[])} />
  </>;
}
