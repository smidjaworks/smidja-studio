// The pipeline stage: import ComfyUI presets and pick the one this project
// renders with. The chosen one wears its kind -- image, video, audio or text --
// and a card under it says what becomes of what it makes: every kind comes back
// into the project and the gallery, but only pictures become frames to build with.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { copyText } from "../lib/download.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { IconAlert, IconCheck, IconComfy, IconPlus } from "../ui/icons.js";
import { EmptyState } from "../ui/empty.js";
import { PlaceHelp } from "../ui/place_help.js";
import { KINDS, KindTag, PipelineIcon, kindOf, makesLine } from "../shared/pipeline_kind.js";
import type { PipelineKind } from "../shared/pipeline_kind.js";
import { PipelineDialog } from "./pipeline_dialog.js";
import type { Workflow } from "./generate_tabs.js";
import { t, tn, tw, w } from "../lib/i18n.js";

// One step of what becomes of what a pipeline makes: [state, title, detail]. `ok` is a step that
// happens, `warn` one that does not yet, `off` one that cannot follow from it.
type OutcomeStep = ["ok" | "warn" | "off", string, string];

const OUTCOME: Record<PipelineKind, OutcomeStep[]> = {
  image: [
    ["ok", w("ComfyUI renders it"), w("a picture per prompt")],
    ["ok", w("brought back"), w("into this game, as each one finishes")],
    ["ok", w("assets"), w("keep the good ones, tag and compare them")],
    ["ok", w("build"), w("kept pictures become frames to pick, edit, pack and animate")],
  ],
  video: [
    ["ok", w("ComfyUI renders it"), w("a clip per prompt")],
    ["ok", w("brought back"), w("into this game, each with its first frame as a thumbnail")],
    ["ok", w("assets"), w("plays in the viewer; keep the good ones, tag and compare them")],
    ["ok", w("build"), w("build sprites on a clip extracts its frames, one clip at a time")],
  ],
  audio: [
    ["ok", w("ComfyUI renders it"), w("a track per prompt")],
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
// holds as a typed-in value is shown; a wired one is left out rather than guessed.
function Shape({ workflow }: { workflow: Workflow }): JSX.Element {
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
      </dl>
    </div>
  </section>;
}

function Outcome({ type }: { type: string | null | undefined }): JSX.Element {
  const steps = OUTCOME[kindOf(type)];
  return <section class="outcome" aria-label={t("what happens to what it makes")}>
    <div class="card-label">{t("what happens to what it makes")}</div>
    <ol class="outcome-steps">
      {steps.map(([state, title, detail]) => <li key={title} class={"outcome-step " + state}>
        <span class="outcome-title">
          {state === "ok" && <IconCheck size="sm" />}
          {state === "warn" && <IconAlert size="sm" />}
          {tw(title)}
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
  const showBanner = useBanner();
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [isChoosing, setChoosing] = useState(false);
  const [isAsked, setAsked] = useState(false);
  useEffect(() => {
    api.generate.workflows().then((answer) => setWorkflows(answer.workflows)).catch((error) => showBanner.error(error));
  }, [selected, isChoosing]);
  useEffect(() => {
    if (!selected && !isAsked && !held) { setAsked(true); setChoosing(true); }
  }, [selected, isAsked, held]);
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
  held?: boolean;
};

export function PipelineStage({ selected, onSelect, onContinue, comfyHost, onManage, held = false }: PipelineStageProps): JSX.Element {
  const { current, isChoosing, setChoosing } = usePipelines(selected, held);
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
        <button class="btn tonal" onClick={() => setChoosing(true)}>
          <IconPlus size="md" /> {selected ? t("change pipeline") : t("choose pipeline")}
        </button>
        <button class="btn filled" disabled={!selected} onClick={onContinue}>
          {t("continue to prompts →")}
        </button>
      </div>
    </div>
    <div class="stage-body">
      {selected
        ? <Chosen selected={selected} current={current} />
        : <EmptyState icon={IconComfy} title={t("no pipeline chosen")}>{t("Choose one of the imported pipelines; a ComfyUI workflow exported with \"Save (API Format)\" is imported in the game place's pipelines tab.")}</EmptyState>}
    </div>
    {isChoosing && <PipelineDialog current={selected}
      onClose={() => setChoosing(false)} onManage={onManage && (() => { setChoosing(false); onManage(); })}
      onUse={(ref) => { onSelect(ref); setChoosing(false); }} />}
  </div>;
}
