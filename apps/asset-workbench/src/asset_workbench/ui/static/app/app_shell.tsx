// The root: a title bar, the open projects as tabs, the rail, the stepper, one place at a
// time, and the status bar across the window's foot. Project selection, stage navigation, the chosen pipeline and settings live in the
// shell's state (app/shell.ts); each stage fetches and owns its own data.

import type { JSX } from "preact";
import { t } from "../lib/i18n.js";
import { ActivityRail } from "../panels/activity/activity.js";
import { JobsBar } from "../panels/jobs/jobs.js";
import { RecipeLineWatch } from "../panels/jobs/recipe_line.js";
import { LogDock } from "../panels/log/log.js";
import { GuideDrawer } from "../panels/guide_drawer.js";
import { showOnBoard } from "../panels/board/board.js";
import { PlacesRail } from "../panels/places.js";
import { GenerateTabs } from "../stages/generate_tabs.js";
import { CatalogTabs } from "../stages/catalog/row.js";
import { useShell } from "./shell.js";
import type { Shell } from "./shell.js";
import type { Start } from "./start.js";
import { halfOf, placeOfHalf } from "./steps.js";
import { railBadges } from "./stepper_model.js";
import { TitleBar } from "./title_bar.js";
import { ShellStatusBar } from "./shell_status_bar.js";
import { ProjectTabs, gameLabelOf, tabsOf } from "./project_tabs.js";
import { EveryPipelineDialog, ShellDialogs } from "./dialogs.js";
import { HeldNote } from "./held_note.js";
import { RecipeHeldNote } from "./recipe_held_note.js";
import { ProjectStepper } from "./project_stepper.js";
import { PlaceView } from "./place_views.js";
import { SessionDialogs } from "./session_dialogs.js";

type AppProps = { start: Start };

export function App({ start }: AppProps): JSX.Element {
  const shell = useShell(start);
  const { core } = shell;
  const tabs = tabsOf(core);
  const gameLabel = gameLabelOf(tabs, core.activeId);
  const isProjectShown = core.projects.hasFolder === true;
  // Which of the rail's places is lit: generate or compose by the step shown, none on the landing.
  const half = halfOf(core.steps.stage);
  const railPlace = core.place.isInProjects ? (isProjectShown && half ? placeOfHalf(half) ?? null : null) : core.place.place;
  return (
    <div class="shell">
      <TitleBar shell={shell} />
      <ShellDialogs shell={shell} gameLabel={gameLabel} />
      {/* The landing page lists the projects itself, so tabs above it would only repeat it. */}
      {core.projects.hasFolder !== false && <ProjectTabs core={core} actions={shell.actions} tabs={tabs} />}
      <div class="shell-body">
        {isProjectShown && <PlacesRail place={railPlace} onPlace={shell.actions.goPlace}
          badges={railBadges(core.projects.studio, shell.review.toReview)} />}
        <div class="shell-col">
          <ProjectHead shell={shell} />
          <main>
            {/* What covers the place and not the rails beside it (a picture's page) is laid on the column. */}
            <div class="work-col">
              <div class="work-main">
                <PlaceView shell={shell} gameLabel={gameLabel ?? null} />
              </div>
            </div>
            {isProjectShown && core.activity.isPinned && <ShellActivityRail shell={shell} />}
            {isProjectShown && core.jobsRail.isPinned && !shell.jobsPage.isShown && <ShellJobsBar shell={shell} />}
          </main>
          {shell.logDock.isShown && <LogDock open={shell.logDock.isOpen} project={core.projects.studio?.folder ?? null}
            onClose={() => shell.logDock.setOpen(false)}
            onOpenBoard={(boardId) => { showOnBoard(boardId, []); shell.actions.goPlace("board"); }} />}
        </div>
      </div>
      <ShellStatusBar />
      {isProjectShown &&
        <div class="rail-layer">
          {!core.activity.isPinned && <ShellActivityRail shell={shell} />}
          {!core.jobsRail.isPinned && <ShellJobsBar shell={shell} />}
        </div>}
      {/* Over the right edge like the rails, but over settings too: its "?"s open it. */}
      <div class="guide-layer">
        <GuideDrawer place={shell.guide.place} asked={shell.guide.asked} open={shell.guide.isOpen} onClose={shell.guide.close}
          onAsPage={(place) => shell.actions.visitPlace("guide", { page: place.page, at: place.anchor })} />
      </div>
      <SessionDialogs shell={shell} />
      <RecipeLineWatch isOn={isProjectShown} />
    </div>
  );
}

type ShellPartProps = { shell: Shell };

// What sits over the place: the generate tabs and the "every pipeline" dialog, the stepper, the
// catalog's tabs and the notes of a held render line and a held recipes line (over the steps, where
// a refine loop waits on the recipes line, and over the recipes place).
function ProjectHead({ shell }: ShellPartProps): JSX.Element {
  const { core, generateTabs: tabs } = shell;
  const isProjectShown = core.projects.hasFolder === true;
  const isProjectsShown = core.place.isInProjects && isProjectShown;
  const isMake = halfOf(core.steps.stage) === "make";
  const isLinesShown = isProjectsShown || (isProjectShown && core.place.place === "recipes");
  return (
    <>
      {isProjectsShown && isMake && tabs.tabs &&
        <GenerateTabs tabs={tabs.tabs.tabs} closed={tabs.tabs.closed} active={tabs.tabs.active} workflows={tabs.workflows}
          line={shell.renderLine.line} onOpen={tabs.open} onNew={tabs.add} onClose={tabs.close} onReopen={tabs.reopen}
          onEvery={() => tabs.setEveryAsked(true)} onRename={tabs.rename} />}
      {tabs.isEveryAsked && <EveryPipelineDialog shell={shell} />}
      {isProjectsShown && <ProjectStepper shell={shell} />}
      {core.place.isCatalogOpen && isProjectShown &&
        <nav class="cat-nav" aria-label={t("catalog")}><CatalogTabs catalog={core.catalog} /></nav>}
      {isLinesShown && <HeldNote renderLine={shell.renderLine} />}
      <RecipeHeldNote isOn={isLinesShown} renderLine={shell.renderLine} />
    </>
  );
}

// The history rail, docked beside the place when pinned, else a drawer over it.
function ShellActivityRail({ shell }: ShellPartProps): JSX.Element {
  const { core } = shell;
  const { activity } = core;
  // A jump from an event: to the assets, or to the step it was saved in.
  const handleJump = (stageName: string) => {
    if (!activity.isPinned) activity.hide();
    if (["assets", "library", "gallery"].includes(stageName)) core.place.setLibraryOpen(true);
    else { core.place.setPlace("projects"); core.steps.setStage(core.activeId, stageName); }
  };
  return (
    <ActivityRail events={core.projects.events} onReread={core.projects.rereadEvents} pinned={activity.isPinned} open={activity.isPinned ? undefined : activity.isOpen}
      onPin={activity.flipPin} onClose={activity.close} onJump={handleJump} />
  );
}

// The jobs bar, on the same edge: docked when it is the one pinned (out of sight while the jobs
// page shows the same rows), else a drawer over the page; its *open as a page* opens that page.
function ShellJobsBar({ shell }: ShellPartProps): JSX.Element {
  const { jobsRail, activity } = shell.core;
  return (
    <JobsBar rows={shell.jobs.rows} pinned={jobsRail.isPinned} open={jobsRail.isPinned ? undefined : jobsRail.isOpen}
      onPin={jobsRail.flipPin} onClose={jobsRail.close} onHistory={() => { if (!activity.isShown) activity.show(); }}
      onAsPage={shell.jobsPage.open} />
  );
}
