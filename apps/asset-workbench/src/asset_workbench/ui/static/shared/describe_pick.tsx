// Which describe pipeline a likeness check or a grouping runs with: the ones set up, the
// saved choice to start from, and a picker shown only when there is a choice to make.
// The pick page's likeness check, the build hand-off sheet's and the gallery's "by look" use it.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Select } from "../ui/select.js";
import { describeOption } from "./pipeline_kind.js";
import * as api from "../lib/api.js";
import { t } from "../lib/i18n.js";
import { useAnswer } from "../lib/hooks.js";

type DescribeWorkflow = Answer<"getDescribeState">["workflows"][number];

export type DescribePipelines = {
  pipelines: DescribeWorkflow[] | null;
  workflow: string;
  setWorkflow: (workflow: string) => void;
  none: boolean;
};

// `pipelines` is null until known; an empty list means none is set up (or the list could not be
// read, which the picker says the same way). The choice starts at `preferred` (the one used
// before) while it is still set up, else at the saved one.
export function useDescribePipelines(preferred = ""): DescribePipelines {
  const asked = useAnswer(() => api.describe.state(), []);
  const [picked, setWorkflow] = useState(preferred);
  const pipelines = asked.answer?.workflows ?? (asked.error ? [] : null);
  const isStillThere = !asked.answer || asked.answer.workflows.some((one) => one.ref === picked);
  const workflow = picked && isStillThere ? picked : asked.answer?.workflow || "";
  return { pipelines, workflow, setWorkflow, none: pipelines !== null && pipelines.length === 0 };
}

type DescribePipelineSelectProps = { pick: DescribePipelines; disabled?: boolean };

export function DescribePipelineSelect({ pick, disabled }: DescribePipelineSelectProps): JSX.Element | null {
  if (!pick.pipelines || pick.pipelines.length < 2) return null;
  return <Select label={t("describe pipeline")} value={pick.workflow} disabled={disabled}
    options={pick.pipelines.map(describeOption)} onChange={(event) => pick.setWorkflow(event.currentTarget.value)} />;
}
