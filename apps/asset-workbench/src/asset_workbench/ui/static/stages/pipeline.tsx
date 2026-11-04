// The pipeline stage: import ComfyUI presets and pick the one this project
// renders with. The chosen one wears its kind -- image, video, audio or text --
// and a card under it says what becomes of what it makes: every kind comes back
// into the project and the gallery, but only pictures become frames to build with.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { copyText } from "../lib/download.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { IconAlert, IconArrowRight, IconCheck, IconComfy, IconPlus } from "../ui/icons.js";
import { EmptyState } from "../ui/empty.js";
import { KindTag, PipelineIcon, kindOf, makesLine } from "../shared/pipeline_kind.js";
import type { PipelineKind } from "../shared/pipeline_kind.js";
import { PipelineDialog } from "./pipeline_dialog.js";
import type { Workflow } from "./generate_tabs.js";
import { plural } from "../lib/format.js";

// One step of what becomes of what a pipeline makes: [state, title, detail]. `ok` is a step that
// happens, `warn` one that does not yet, `off` one that cannot follow from it.
type OutcomeStep = ["ok" | "warn" | "off", string, string];

const OUTCOME: Record<PipelineKind, OutcomeStep[]> = {
  image: [
    ["ok", "ComfyUI renders it", "a picture per prompt"],
    ["ok", "brought back", "into this project, as each one finishes"],
    ["ok", "assets", "keep the good ones, tag and compare them"],
    ["ok", "build", "kept pictures become frames to pick, edit, pack and animate"],
  ],
  video: [
    ["ok", "ComfyUI renders it", "a clip per prompt"],
    ["ok", "brought back", "into this project, each with its first frame as a thumbnail"],
    ["ok", "assets", "plays in the viewer; keep the good ones, tag and compare them"],
    ["ok", "build", "build sprites on a clip extracts its frames, one clip at a time"],
  ],
  audio: [
    ["ok", "ComfyUI renders it", "a track per prompt"],
    ["ok", "brought back", "into this project, each with its waveform as a thumbnail"],
    ["ok", "assets", "plays on its tile and in the viewer, beside its caption and lyrics"],
    ["off", "build", "sound has no frames to build from"],
  ],
  text: [
    ["ok", "reads a picture", "and answers in words"],
    ["ok", "describe and refine", "chosen in the describe dialog and the refine panel"],
    ["off", "not for rendering", "choose an image pipeline to render prompts"],
  ],
};

const ARTICLE: Record<PipelineKind, string> = { image: "an", video: "a", audio: "an", text: "a" };

type Fact = Workflow["shape"][number];

// What the pipeline takes, unless its graph says so itself (a music graph: a caption + lyrics), then its own facts.
function factsOf(workflow: Workflow): Fact[] {
  const kind = kindOf(workflow.type);
  const hasNeeds = !!(workflow.needs && workflow.needs.length);
  const takes = hasNeeds ? `a prompt + ${plural(workflow.needs.length, "picture")}` : kind === "text" ? "a picture" : "a prompt";
  const isOwn = (workflow.shape || []).some((fact) => fact.label === "takes");
  return [
    ...(isOwn ? [] : [{ label: "takes", value: takes, source: hasNeeds ? workflow.needs.join(", ") : "" }]),
    ...(workflow.shape || []),
  ];
}

// What one render of the chosen pipeline is: what it takes, and the size, length and
// format its graph saves with, each naming the node it was read from. Only what the graph
// holds as a typed-in value is shown; a wired one is left out rather than guessed.
function Shape({ workflow }: { workflow: Workflow }): JSX.Element {
  const kind = kindOf(workflow.type);
  return <section class="shape" aria-label="what one render is">
    <span class={"shape-icon k-" + kind}><PipelineIcon type={kind} size={28} /></span>
    <div class="shape-main">
      <div class="shape-title">{ARTICLE[kind]} {kind} pipeline: {makesLine(workflow)}</div>
      <dl class="shape-facts">
        {factsOf(workflow).map((fact) => <div key={fact.label} class="shape-fact">
          <dt>{fact.label}</dt>
          <dd>{fact.value}</dd>
          {fact.source && <dd class="shape-source">{fact.source}</dd>}
        </div>)}
      </dl>
    </div>
  </section>;
}

function Outcome({ type }: { type: string | null | undefined }): JSX.Element {
  const steps = OUTCOME[kindOf(type)];
  return <section class="outcome" aria-label="what happens to what it makes">
    <div class="card-label">what happens to what it makes</div>
    <ol class="outcome-steps">
      {steps.map(([state, title, detail]) => <li key={title} class={"outcome-step " + state}>
        <span class="outcome-title">
          {state === "ok" && <IconCheck size="sm" />}
          {state === "warn" && <IconAlert size="sm" />}
          {title}
        </span>
        <span class="outcome-detail">{detail}</span>
      </li>)}
    </ol>
  </section>;
}

// The imported pipelines, read again when the choice changes or the dialog shuts; with nothing
// chosen the dialog is the only thing to do, so it opens.
function usePipelines(selected: string | null | undefined) {
  const showBanner = useBanner();
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [isChoosing, setChoosing] = useState(false);
  const [isAsked, setAsked] = useState(false);
  useEffect(() => {
    api.generate.workflows().then((answer) => setWorkflows(answer.workflows)).catch((error) => showBanner.error(error));
  }, [selected, isChoosing]);
  useEffect(() => {
    if (!selected && !isAsked) { setAsked(true); setChoosing(true); }
  }, [selected, isAsked]);
  const current = workflows.find((workflow) => workflow.ref === selected || workflow.name === selected) || null;
  return { current, isChoosing, setChoosing };
}

// ComfyUI can't be told to preload a particular workflow from outside, so the best we can do is
// open it (the same frontend ComfyUI Desktop serves) and put the chosen preset's path on the
// clipboard, ready for its Workflow > Open.
function useOpenInComfy(comfyHost: string | null | undefined, current: Workflow | null) {
  const showBanner = useBanner();
  return async () => {
    if (!comfyHost) return;
    window.open(comfyHost, "_blank", "noopener");
    const path = current?.path;
    if (!path) {
      showBanner.done("opened ComfyUI");
      return;
    }
    if (await copyText(path)) {
      showBanner.done("opened ComfyUI — preset path copied; load it with Workflow › Open or by dragging the file in");
    } else {
      showBanner.done(`opened ComfyUI — load this preset: ${path}`);
    }
  };
}

type ChosenProps = { selected: string; current: Workflow | null };

function Chosen({ selected, current }: ChosenProps): JSX.Element {
  return <>
    <div class="preset-list">
      <div class="preset on static">
        <span class="p-icon"><PipelineIcon type={current?.type} /></span>
        <span class="p-name">{current?.name || selected}</span>
        <span class="p-type">{current ? current.scope : ""}</span>
        {current && <KindTag type={current.type} />}
        <span class="p-check"><IconCheck size="md" /></span>
      </div>
    </div>
    {current && <Shape workflow={current} />}
    {current && <Outcome type={current.type} />}
  </>;
}

type PipelineStageProps = {
  selected: string | null | undefined;
  onSelect: (ref: string) => void;
  onContinue: () => void;
  comfyHost?: string | null;
  onManage?: (() => void) | null;
};

export function PipelineStage({ selected, onSelect, onContinue, comfyHost, onManage }: PipelineStageProps): JSX.Element {
  const { current, isChoosing, setChoosing } = usePipelines(selected);
  const openInComfy = useOpenInComfy(comfyHost, current);
  return <div class="stage">
    <div class="stage-head">
      <span class="stage-title">choose a pipeline</span>
      <span class="grow"></span>
      <div class="actions">
        <button type="button" class="btn tonal comfy" disabled={!comfyHost} onClick={openInComfy}
          title={comfyHost ? "open ComfyUI and copy the selected preset's path" : "set the ComfyUI host in settings first"}>
          <IconComfy size="md" /> open in ComfyUI
        </button>
        <button class="btn tonal" onClick={() => setChoosing(true)}>
          <IconPlus size="md" /> {selected ? "change pipeline" : "choose pipeline"}
        </button>
        <button class="btn filled" disabled={!selected} onClick={onContinue}>
          continue to prompts <IconArrowRight size="md" />
        </button>
      </div>
    </div>
    <div class="stage-body">
      {selected
        ? <Chosen selected={selected} current={current} />
        : <EmptyState icon={IconComfy} title="no pipeline chosen">Choose one of the imported pipelines; a
            ComfyUI workflow exported with "Save (API Format)" is imported in the game place's pipelines tab.</EmptyState>}
    </div>
    {isChoosing && <PipelineDialog current={selected}
      onClose={() => setChoosing(false)} onManage={onManage && (() => { setChoosing(false); onManage(); })}
      onUse={(ref) => { onSelect(ref); setChoosing(false); }} />}
  </div>;
}
