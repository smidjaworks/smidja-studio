// Generate stage: with the pipeline already chosen, set the render knobs, queue
// every prompt through ComfyUI, and watch the images arrive.
//
// One column (canvas D3 A2): what a render always needs is always on screen (the pipeline, its
// picture slots, the count, size, seed, seed strategy and scope); the rest (palette, sweep, the
// workflow's optional parameters) folds to a line saying what it is set to, a FoldSection each.
//
// The parts: use_run.ts (the line, the prompts, the last run), use_settings.ts (the knobs and the
// optional parameters), use_sources.ts (the source pictures), use_render_calls.ts (render, retry,
// sweep); setup.tsx, folds.tsx and run_view.tsx draw them.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { StaleNote } from "../../shared/row_render.js";
import { useFolds } from "../../ui/fold_section.js";
import { EmptyState } from "../../ui/empty.js";
import { IconComfy } from "../../ui/icons.js";
import { PlaceHelp } from "../../ui/place_help.js";
import { UNITS } from "../../shared/pipeline_kind.js";
import { workflowOf } from "../../shared/pipelines_model.js";
import { useRenderHost } from "../../shared/render_host.js";
import { usePipelineShape } from "../clip_sources.js";
import { RenderBar } from "../generate_bar.js";
import { paletteBlocker } from "../generate_palette.js";
import { NO_SWEEP } from "../generate_sweep.js";
import { trackEach } from "../generate_track.js";
import type { Workflow } from "../generate_tabs.js";
import { allUnread, averageSeconds, blockerOf, missingNumbers, perPromptOf } from "./generate_model.js";
import { RenderFolds } from "./folds.js";
import { LineView, RunLightbox, RunView, SourcePickerDialog } from "./run_view.js";
import { RenderSetup } from "./setup.js";
import { isRefsOn, useRenderCalls } from "./use_render_calls.js";
import { useRenderLine, useRun } from "./use_run.js";
import { assetRecipe, useParams, useSettings } from "./use_settings.js";
import { useSources } from "./use_sources.js";
import { t, tn } from "../../lib/i18n.js";

type Tabs = Answer<"getGenerateTabs">;

// The blocker's ↑: into the palette fold, or to the first slot in the way (its first empty row, or its choose button).
function focusBlocker(isPaletteBlock: boolean, node: string | null, openPalette: () => void): void {
  if (isPaletteBlock) {
    openPalette();
    requestAnimationFrame(() => {
      const head = document.querySelector<HTMLElement>(".render-fold-palette .fold-head");
      if (head) { head.scrollIntoView({ block: "center" }); head.focus({ preventScroll: true }); }
    });
    return;
  }
  const root = node != null && document.querySelector(`.source-field[data-node="${CSS.escape(String(node))}"]`);
  if (!root) return;
  const target = root.querySelector<HTMLElement>(".source-row.pick[data-needs]")
    || root.querySelector<HTMLElement>(".source-choose .btn, .source-row .btn");
  root.scrollIntoView({ block: "center" });
  if (target) target.focus({ preventScroll: true });
}

type UseGenerateOptions = { pipeline: string | null | undefined; tab: string; onChanged?: (() => void) | null };

function useGenerateStage({ pipeline, tab, onChanged }: UseGenerateOptions) {
  const line = useRenderLine(tab);
  const { preset, unread: shapeUnread } = usePipelineShape(pipeline);
  // The preset is still the former pipeline's until this one's is read; its host is not this one's.
  const to = useRenderHost(tab, pipeline, workflowOf(preset ? [preset] : [], pipeline)?.host);
  const run = useRun(line, { pipeline, host: to.asked }, onChanged);
  const settings = useSettings(tab, pipeline, preset);
  // The folds under the essentials, open and pinned as this person left them (every project).
  const folds = useFolds("generate.folds");
  const params = useParams(pipeline, !!folds.fold("params").open, settings);
  const sources = useSources({ pipeline, prompts: run.prompts, images: run.images, setImages: run.setImages,
    start: assetRecipe(settings.recipe, pipeline)?.sources ?? null });
  const calls = useRenderCalls({ pipeline, settings, params, sources, run, host: to.asked }, onChanged);
  const [sweepAxes, setSweepAxes] = useState(NO_SWEEP);
  const [openAt, setOpenAt] = useState<number | null>(null);
  const missing = isRefsOn(settings, sources) ? [] : sources.shownSources.filter((source) => sources.gaps(source) > 0);
  const unread = allUnread([shapeUnread, settings.unread, sources.unread]);
  const paletteBlock = settings.isAudio ? null : paletteBlocker(settings.palette, sources.hasPaletteSlot);
  const numbers = missingNumbers(missing, sources.chosen, run.prompts, sources.imageOf);
  // A slot is drawn as what the render waits on only while it is the one thing in the way.
  const isSlotsBlock = !!pipeline && !unread && run.prompts.length > 0 && !paletteBlock && missing.length > 0;
  return { line, run, to, preset, settings, folds, params, sources, calls, sweepAxes, setSweepAxes, openAt, setOpenAt, missing, unread,
    paletteBlock, isSlotsBlock, blocking: new Set(isSlotsBlock ? missing.map((source) => source.node) : []),
    blocker: blockerOf({ pipeline, isUnread: !!unread, prompts: run.prompts.length, paletteBlock, missing: missing.length, numbers }) };
}

type Stage = ReturnType<typeof useGenerateStage>;

// The bar under the form: the cost of pressing render, and what stops it.
function Bar({ stage }: { stage: Stage }): JSX.Element {
  const { settings, run, line, calls } = stage;
  const { knobs, length } = settings;
  const each = knobs && settings.isAudio ? trackEach(knobs.track, settings.knobValues.track || {})
    : length && length.seconds ? t("≈ {n} s each", { n: Number(length.seconds.toFixed(1)) }) : "";
  const isBlockerShown = !stage.unread && (stage.isSlotsBlock || !!stage.paletteBlock);
  return <RenderBar to={stage.to} prompts={run.prompts.length} per={perPromptOf(settings.perPrompt)}
    seconds={averageSeconds(run.images)} blocker={stage.blocker} unit={UNITS[settings.kind]} each={each}
    rendering={calls.busy > 0 || run.isRendering} waiting={line.queued.length} onRender={calls.queue}
    onBlocker={isBlockerShown ? () => focusBlocker(!!stage.paletteBlock, stage.missing[0]?.node ?? null, () => stage.folds.openFold("palette")) : null} />;
}

// What and how to render, and the folds under it.
function Form({ stage, pipeline, goPipeline }: { stage: Stage; pipeline: string; goPipeline?: (() => void) | null }): JSX.Element {
  const { settings, sources, run } = stage;
  const unit = UNITS[settings.kind];
  return <>
    <RenderSetup pipeline={pipeline} preset={stage.preset} settings={settings} sources={sources} prompts={run.prompts}
      images={run.images} blocking={stage.blocking} missing={stage.missing} unread={stage.unread} unit={unit} goPipeline={goPipeline} />
    <RenderFolds pipeline={pipeline} settings={settings} params={stage.params} hasPaletteSlot={sources.hasPaletteSlot} images={run.images}
      fold={stage.folds.fold} sweepAxes={stage.sweepAxes} onSweepAxes={stage.setSweepAxes}
      renders={run.prompts.length * perPromptOf(settings.perPrompt)} unit={unit} isBlocked={!!stage.blocker}
      skipped={stage.calls.skipped} onSweep={stage.calls.sweep} />
  </>;
}

type GenerateStageProps = {
  pipeline: string | null | undefined;
  tab?: string;
  tabs?: Tabs | null;
  workflows?: Workflow[];
  onTab?: ((id: string) => void) | null;
  onChanged?: (() => void) | null;
  goGallery: () => void;
  // The review of the last run's own renders, by the render line's jobs that made it.
  goReview: (jobs: string[]) => void;
  goPipeline?: (() => void) | null;
};

export function GenerateStage({ pipeline, tab = "1", tabs, workflows = [], onTab, onChanged, goGallery, goReview, goPipeline }: GenerateStageProps): JSX.Element {
  const stage = useGenerateStage({ pipeline, tab, onChanged });
  const { run, preset, line } = stage;
  return <div class="stage">
    <div class="stage-head">
      <span class="stage-title">{t("render the prompts")}</span><PlaceHelp />
      <span class="hint">{tn(run.prompts.length, "{n} prompt ready", "{n} prompts ready")}{preset ? " · " + preset.name : ""}</span>
    </div>
    <div class="stage-body">
      <StaleNote rr={run.rr} />
      {!pipeline
        ? <EmptyState icon={IconComfy} title={t("no pipeline chosen")}>{t("Choose one in the pipeline step first.")}</EmptyState>
        : <Form stage={stage} pipeline={pipeline} goPipeline={goPipeline} />}
    </div>
    <LineView line={line} run={run} tabs={tabs} workflows={workflows} onTab={onTab} />
    <RunView line={line} run={run} onRetry={stage.calls.retry} onOpen={stage.setOpenAt} goGallery={goGallery} goReview={goReview} />
    <Bar stage={stage} />
    <SourcePickerDialog sources={stage.sources} images={run.images} />
    <RunLightbox run={run} openAt={stage.openAt} onOpenAt={stage.setOpenAt} />
  </div>;
}
