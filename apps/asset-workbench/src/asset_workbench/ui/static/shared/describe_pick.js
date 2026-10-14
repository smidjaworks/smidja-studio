"use strict";

// Which describe pipeline a likeness check or a grouping runs with: the ones set up, the
// saved choice to start from, and a picker shown only when there is a choice to make.
// The build hand-off sheet's check and the gallery's "by look" use it.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Select } from "../ui/components.js";
import { describeOption } from "./pipeline_kind.js";
import * as api from "../lib/api.js";

// `pipelines` is null until known; an empty list means none is set up.
export function useDescribePipelines() {
  const [pipelines, setPipelines] = useState(null);
  const [workflow, setWorkflow] = useState("");
  useEffect(() => {
    api.describe.state()
      .then((d) => { setPipelines(d.workflows); setWorkflow(d.workflow || ""); })
      .catch(() => setPipelines([]));
  }, []);
  return { pipelines, workflow, setWorkflow, none: pipelines !== null && pipelines.length === 0 };
}

export function DescribePipelineSelect({ pick, disabled }) {
  if (!pick.pipelines || pick.pipelines.length < 2) return null;
  return html`<${Select} label="describe pipeline" value=${pick.workflow} disabled=${disabled}
    options=${pick.pipelines.map(describeOption)} onChange=${(e) => pick.setWorkflow(e.currentTarget.value)} />`;
}

// The pipeline's name, for "checked with …".
export const pipelineName = (ref) => String(ref || "").split(":").pop();
