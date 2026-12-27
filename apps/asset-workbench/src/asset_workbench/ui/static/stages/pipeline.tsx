// The pipeline stage: import ComfyUI presets and pick the one this project
// renders with. The chosen one wears its kind -- image, video, audio or text --
// and a card under it says what becomes of what it makes: every kind comes back
// into the project and the gallery, but only pictures become frames to build with.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { copyText } from "../lib/download.js";
import { useBanner } from "../ui/banner.js";
import { IconCheck, IconComfy, IconPlus } from "../ui/icons.js";
import { EmptyState } from "../ui/empty.js";
import { PlaceHelp } from "../ui/place_help.js";
import { KINDS, KindTag, PipelineIcon, kindOf, makesLine } from "../shared/pipeline_kind.js";
import type { PipelineKind } from "../shared/pipeline_kind.js";
import { PipelineDialog } from "./pipeline_dialog.js";
import { RunsOnSelect, useSetHost } from "../shared/host_select.js";
import { useComfyHosts } from "../state/comfy_hosts.js";
import { PipelineTakes } from "../shared/pipeline_takes.js";
import { useWorkflowList } from "../shared/edit_workflows.js";
import { workflowOf } from "../shared/pipelines_model.js";
import type { Workflow } from "./generate_tabs.js";
import { t, tn, tw, w } from "../lib/i18n.js";

// One step of what becomes of what a pipeline makes: [state, title, detail]. `ok` is a step that
// happens, `off` one that cannot follow from it.
type OutcomeStep = ["ok" | "off", string, string];

// The step a pipeline that runs on a host of its own names that host in.
const RENDERS = w("ComfyUI renders it");

const OUTCOME: Record<PipelineKind, OutcomeStep[]> = {
  image: [
    ["ok", RENDERS, w("a picture per prompt")],
    ["ok", w("brought back"), w("into this game, as each one finishes")],
    ["ok", w("assets"), w("keep the good ones, tag and compare them")],
    ["ok", w("build"), w("kept pictures become frames to pick, edit, pack and animate")],
  ],
  video: [
    ["ok", RENDERS, w("a clip per prompt")],
    ["ok", w("brought back"), w("into this game, each with its first frame as a thumbnail")],
    ["ok", w("assets"), w("plays in the viewer; keep the good ones, tag and compare them")],
    ["ok", w("build"), w("build sprites on a clip extracts its frames, one clip at a time")],
  ],
  audio: [
    ["ok", RENDERS, w("a track per prompt")],
    ["ok", w("brought back"), w("into this game, each with its waveform as a thumbnail")],
    ["ok", w("assets"), w("plays on its tile and in the viewer, beside its caption and lyrics")],
    ["off", w("build"), w("sound has no frames to build from")],
  ],
  text: [
    ["ok", w("reads a picture"), w("and answers in words")],
    ["ok", w("describe and refine"), w("chosen in the describe dialog and the refine panel")],
    ["off", w("not for rendering"), w("choose an image pipeline to render prompts")],
  ],
};

type Fact = Workflow["shape"][number];

// What the pipeline takes, unless its graph says so itself (a music graph: a caption + lyrics), then its own facts.
function factsOf(workflow: Workflow): Fact[] {
  const kind = kindOf(workflow.type);
  const hasNeeds = !!(workflow.needs && workflow.needs.length);
  const takes = hasNeeds ? tn(workflow.needs.length, "a prompt + {n} picture", "a prompt + {n} pictures") : kind === "text" ? t("a picture") : t("a prompt");
  const isOwn = (workflow.shape || []).some((fact) => fact.label === "takes");
  return [
    ...(isOwn ? [] : [{ label: t("takes"), value: takes, source: hasNeeds ? workflow.needs.join(", ") : "" }]),
    ...(workflow.shape || []),
  ];
}

// What one render of the chosen pipeline is: what it takes, and the size, length and
// format its graph saves with, each naming the node it was read from. Only what the graph
// holds as a typed-in value is shown; a wired one is left out rather than guessed. With more than
// one ComfyUI saved, where it runs is chosen here too.
function Shape({ workflow, onHost }: { workflow: Workflow; onHost: (host: string | null) => void }): JSX.Element {
  const hasHosts = useComfyHosts().hosts.length > 0;
  const kind = kindOf(workflow.type);
  return <section class="shape" aria-label={t("what one render is")}>
    <span class={"shape-icon k-" + kind}><PipelineIcon type={kind} size={28} /></span>
    <div class="shape-main">
      <div class="shape-title">{tw(KINDS[kind].one)}: {makesLine(workflow)}</div>
      <dl class="shape-facts">
        {factsOf(workflow).map((fact) => <div key={fact.label} class="shape-fact">
          <dt>{fact.label}</dt>
          <dd>{fact.value}</dd>
          {fact.source && <dd class="shape-source">{fact.source}</dd>}
        </div>)}
        {hasHosts && <div class="shape-fact">
          <dt>{t("runs on")}</dt>
          <dd><RunsOnSelect workflow={workflow} onHost={onHost} /></dd>
          <dd class="shape-source">{workflow.scope === "project" ? t("every render of this pipeline") : t("every render of this pipeline, in every game")}</dd>
        </div>}
      </dl>
      <PipelineTakes workflow={workflow} />
    </div>
  </section>;
}

function Outcome({ workflow }: { workflow: Workflow }): JSX.Element {
  const steps = OUTCOME[kindOf(workflow.type)];
  const host = useComfyHosts().hosts.find((each) => each.id === workflow.host);
  const titleOf = (title: string): string => (host && title === RENDERS ? t("ComfyUI renders it on {host}", { host: host.name }) : tw(title));
  return <section class="outcome" aria-label={t("what happens to what it makes")}>
    <div class="card-label">{t("what happens to what it makes")}</div>
    <ol class="outcome-steps">
      {steps.map(([state, title, detail]) => <li key={title} class={"outcome-step " + state}>
        <span class="outcome-title">
          {state === "ok" && <IconCheck size="sm" />}
          {titleOf(title)}
        </span>
        <span class="outcome-detail">{tw(detail)}</span>
      </li>)}
    </ol>
  </section>;
}

// The imported pipelines, read again when the choice changes or the dialog shuts; with nothing
// chosen the dialog is the only thing to do, so it opens, once nothing else is over the step
// (`held`: settings opened by its address as the page loads).
function usePipelines(selected: string | null | undefined, held: boolean) {
  const [isChoosing, setChoosing] = useState(false);
  const [isAsked, setAsked] = useState(false);
  const [workflows, setWorkflows] = useWorkflowList([selected, isChoosing]);
  const setHost = useSetHost(setWorkflows);
  useEffect(() => {
    if (!selected && !isAsked && !held) { setAsked(true); setChoosing(true); }
  }, [selected, isAsked, held]);
  const current = workflowOf(workflows || [], selected) ?? null;
  return { current, isChoosing, setChoosing, setHost };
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
      showBanner.done(t("opened ComfyUI"));
      return;
    }
    if (await copyText(path)) {
      showBanner.done(t("opened ComfyUI — preset path copied; load it with Workflow › Open or by dragging the file in"));
    } else {
      showBanner.done(t("opened ComfyUI — load this preset: {path}", { path }));
    }
  };
}

type ChosenProps = { selected: string; current: Workflow | null; onHost: (workflow: Workflow, host: string | null) => void };

function Chosen({ selected, current, onHost }: ChosenProps): JSX.Element {
  return <>
    <div class="preset-list stack gap-6">
      <div class="preset on static">
        <span class="p-icon"><PipelineIcon type={current?.type} /></span>
        <span class="p-name">{current?.name || selected}</span>
        <span class="p-type">{current ? current.scope : ""}</span>
        {current && <KindTag type={current.type} />}
        <span class="p-check"><IconCheck size="md" /></span>
      </div>
    </div>
    {current && <Shape workflow={current} onHost={(host) => onHost(current, host)} />}
    {current && <Outcome workflow={current} />}
  </>;
}

type PipelineStageProps = {
  selected: string | null | undefined;
  onSelect: (ref: string) => void;
  onContinue: () => void;
  comfyHost?: string | null;
  onManage?: (() => void) | null;
  held?: boolean;
};

export function PipelineStage({ selected, onSelect, onContinue, comfyHost, onManage, held = false }: PipelineStageProps): JSX.Element {
  const { current, isChoosing, setChoosing, setHost } = usePipelines(selected, held);
  const openInComfy = useOpenInComfy(comfyHost, current);
  return <div class="stage">
    <div class="stage-head">
      <span class="stage-title">{t("choose a pipeline")}</span><PlaceHelp />
      <span class="grow"></span>
      <div class="actions">
        <button type="button" class="btn tonal comfy" disabled={!comfyHost} onClick={openInComfy}
          title={comfyHost ? t("open ComfyUI and copy the selected preset's path") : t("set the ComfyUI host in settings first")}>
          <IconComfy size="md" /> {t("open in ComfyUI")}
        </button>
        <button type="button" class="btn tonal" onClick={() => setChoosing(true)}>
          <IconPlus size="md" /> {selected ? t("change pipeline") : t("choose pipeline")}
        </button>
        <button type="button" class="btn filled" disabled={!selected} onClick={onContinue}>
          {t("continue to prompts →")}
        </button>
      </div>
    </div>
    <div class="stage-body">
      {selected
        ? <Chosen selected={selected} current={current} onHost={setHost} />
        : <EmptyState icon={IconComfy} title={t("no pipeline chosen")}>{t("Choose one of the imported pipelines; a workflow saved from ComfyUI is imported in the game place's pipelines tab.")}</EmptyState>}
    </div>
    {isChoosing && <PipelineDialog current={selected}
      onClose={() => setChoosing(false)} onManage={onManage && (() => { setChoosing(false); onManage(); })}
      onUse={(ref) => { onSelect(ref); setChoosing(false); }} />}
  </div>;
}
