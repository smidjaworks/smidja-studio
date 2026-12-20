// What the open project's steps draw: each make step its own stage, every build step one
// BuildStage named by its step, and "opening the game…" until its step and its remembered
// choices are known. With no game open, the landing page.

import type { JSX } from "preact";
import { t } from "../lib/i18n.js";
import { Loading } from "../ui/empty.js";
import { Landing } from "../stages/landing.js";
import { PipelineStage } from "../stages/pipeline.js";
import { PromptsStage } from "../stages/prompts/prompts.js";
import { GenerateStage } from "../stages/generate/generate.js";
import { BuildStage } from "../stages/build/build.js";
import { BUILD_NAMES } from "./steps.js";
import { reviewOf } from "../shared/run_review.js";
import type { GenerateTabsAnswer } from "./generate_tabs.js";
import type { Shell } from "./shell.js";

type StepViewProps = { shell: Shell; gameLabel: string | null };

// The make steps, each the active generate tab's.
function MakeView({ shell, step }: { shell: Shell; step: string }): JSX.Element {
  const { core, actions, generateTabs: tabs } = shell;
  const { activePipeline } = core.pipelines;
  const { bump } = core.projects;
  const goStep = (name: string) => core.steps.setStage(core.activeId, name);
  const activeTab = tabs.tabs?.active;
  if (step === "pipeline") {
    return <PipelineStage key={"tab:" + activeTab} selected={activePipeline} onSelect={tabs.setPipeline}
      comfyHost={shell.settingsDialog.settings?.comfy_host} onManage={() => actions.visitGame("pipelines")}
      held={shell.settingsDialog.isOpen}
      onContinue={() => goStep("prompts")} />;
  }
  if (step === "prompts") {
    return <PromptsStage key={"tab:" + activeTab} pipeline={activePipeline} onChanged={bump}
      tabs={tabs.tabs} workflows={tabs.workflows}
      onTabsChanged={(answer: GenerateTabsAnswer, next?: string | null) => (next ? tabs.takeTabs(answer, next) : tabs.setTabs(answer))}
      onContinue={() => goStep("generate")}
      onGallery={() => actions.visitAssets({ state: "all", q: "tab:" + (activeTab ?? "1") })} />;
  }
  return <GenerateStage key={"tab:" + activeTab} tab={activeTab ?? "1"}
    tabs={tabs.tabs} workflows={tabs.workflows} onTab={tabs.open} pipeline={activePipeline} onChanged={bump}
    goGallery={() => actions.visitAssets({ state: "to_review", q: "tab:" + (activeTab ?? "1") })}
    goReview={(jobs) => actions.visitAssets(reviewOf(jobs))}
    goPipeline={() => goStep("pipeline")} />;
}

const MAKE_VIEWS = ["pipeline", "prompts", "generate"];

type BuildViewProps = StepViewProps & { step: string };

// The build steps, one BuildStage named by the step shown.
function BuildView({ shell, gameLabel, step }: BuildViewProps): JSX.Element {
  const { core } = shell;
  const goStep = (name: string) => core.steps.setStage(core.activeId, name);
  return (
    <BuildStage name={step} version={core.projects.version} onSaved={core.projects.bump}
      animationsAsk={core.steps.animationsAsk}
      onContinue={() => {
        const next = BUILD_NAMES[BUILD_NAMES.indexOf(step) + 1];
        if (next) goStep(next);
      }}
      onManage={() => shell.actions.visitAssets({ state: "all", kind: "frameset" })}
      onFootage={core.activeId ? () => core.asks.setSourcesAsk({ adding: true }) : null}
      game={gameLabel}
      onNewSet={() => core.place.setLibraryOpen(true)}
      onBack={(back) => shell.actions.visitPlace(back.place, back.params)}
      onStart={(name: string) => goStep(name)} />
  );
}

// The project's steps, or the landing page with no game open.
export function ProjectsView({ shell, gameLabel }: StepViewProps): JSX.Element {
  const { core, actions, prefsKey, prefsFor } = shell;
  const { hasFolder, entries } = core.projects;
  const { stage } = core.steps;
  if (hasFolder === true) {
    return (
      <div class="project" key={prefsKey ?? undefined}>
        {stage === null || prefsFor !== prefsKey
          ? <Loading>{t("opening the game…")}</Loading>
          : MAKE_VIEWS.includes(stage) ? <MakeView shell={shell} step={stage} /> : <BuildView shell={shell} gameLabel={gameLabel} step={stage} />}
      </div>
    );
  }
  if (hasFolder === false) {
    return <Landing entries={entries} onOpen={actions.openEntry} onNew={actions.addProject}
      onRemoved={core.projects.refresh} onRelocate={actions.relocateEntry} />;
  }
  return <Loading>{t("reading your games…")}</Loading>;
}
