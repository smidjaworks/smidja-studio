// Which inputs of a pipeline's workflow take the prompt and the lyrics (canvas 2026-12-27, Q), on
// the pipeline step's card. Both are found by themselves; this is for a workflow where the wrong
// one was found, or none. What is chosen is kept beside the workflow, for every render of it.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { t } from "../lib/i18n.js";
import { useBanner } from "../ui/banner.js";
import { Select } from "../ui/select.js";
import { kindOf } from "./pipeline_kind.js";
import type { Workflow } from "./pipelines_model.js";

type Takes = Answer<"getWorkflowTakes">;
type Take = Takes["prompt"];
type Role = "prompt" | "lyrics";

// A starter maps as it should and a text pipeline takes no prompt: neither is asked about.
const isAsked = (workflow: Workflow): boolean => workflow.scope !== "starter" && kindOf(workflow.type) !== "text";

function useTakes(workflow: Workflow) {
  const [takes, setTakes] = useState<Takes | null>(null);
  const showBanner = useBanner();
  const { ref } = workflow;
  useEffect(() => {
    let isCurrent = true;
    setTakes(null);
    if (isAsked(workflow)) api.generate.takes(ref).then((answer) => { if (isCurrent) setTakes(answer); }).catch((error) => { if (isCurrent) showBanner.error(error); });
    return () => { isCurrent = false; };
  }, [ref]);
  const byHand = (take: Take): string | null => (take?.by_hand ? take.input : null);
  // Choosing the input the other one has swaps the two: on one input the lyrics alone would be sung.
  const say = (role: Role, input: string | null) => {
    if (!takes) return;
    const other = role === "prompt" ? "lyrics" : "prompt";
    const next = { prompt: byHand(takes.prompt), lyrics: byHand(takes.lyrics) };
    next[role] = input;
    if (input && input === takes[other]?.input) next[other] = takes[role]?.input ?? null;
    api.generate.setTakes(ref, next)
      .then(setTakes).catch((error) => { showBanner.error(error); });
  };
  return { takes, say };
}

type TakeSelectProps = { label: string; take: Take; inputs: Takes["inputs"]; onSay: (input: string | null) => void };

function TakeSelect({ label, take, inputs, onSay }: TakeSelectProps): JSX.Element {
  const rows = inputs.map((each): Choice => ({ value: each.input, label: `${each.label} · ${each.node}`, desc: each.input }));
  const known = inputs.some((each) => each.input === take?.input);
  const first: Choice[] = take?.by_hand ? [{ value: "", label: t("find it by itself") }]
    : !take ? [{ value: "", label: t("choose an input…") }] : known ? [] : [{ value: take.input, label: take.input }];
  return <Select label={label} value={take?.input ?? ""} options={[...first, ...rows]}
    onChange={(event) => { if (event.currentTarget.value !== (take?.input ?? "")) onSay(event.currentTarget.value || null); }} />;
}

export function PipelineTakes({ workflow }: { workflow: Workflow }): JSX.Element | null {
  const { takes, say } = useTakes(workflow);
  // Nothing to choose helps then, so nothing is offered.
  if (takes?.why === "sampler") {
    return <div class="shape-takes"><p class="hint warn">{t("this workflow has no sampler the app knows (KSampler, KSamplerAdvanced, SamplerCustom, SamplerCustomAdvanced) with a seed to set, so it cannot be rendered here.")}</p></div>;
  }
  if (!takes || !takes.inputs.length) return null;
  const hasLyrics = kindOf(workflow.type) === "audio" || !!takes.lyrics;
  return <div class="shape-takes">
    <div class="fields">
      <TakeSelect label={t("the prompt goes to")} take={takes.prompt} inputs={takes.inputs} onSay={(prompt) => say("prompt", prompt)} />
      {hasLyrics && <TakeSelect label={t("the lyrics go to")} take={takes.lyrics} inputs={takes.inputs} onSay={(lyrics) => say("lyrics", lyrics)} />}
    </div>
    {takes.prompt
      ? <p class="hint">{takes.prompt.by_hand || takes.lyrics?.by_hand
        ? t("chosen by hand, for every render of this pipeline")
        : t("found by itself; choose another input when it is the wrong one. Kept for this pipeline.")}</p>
      : <p class="hint warn">{t("no input for the prompt was found in this workflow. Choose which one takes it, and it can render.")}</p>}
  </div>;
}
