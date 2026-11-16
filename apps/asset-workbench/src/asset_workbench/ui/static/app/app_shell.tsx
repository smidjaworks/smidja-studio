// The root: a title bar, the open projects as tabs, the rail, the stepper, and one place at a
// time. Project selection, stage navigation, the chosen pipeline and settings live in the
// shell's state (app/shell.ts); each stage fetches and owns its own data.
//
// The settings page, while it is shown, takes everything under the title bar: the tabs, the rail
// and the place stay as they are under it, hidden (style.css `.shell.in-settings`), so going back
// finds the place as it was left, a half-written prompt and all.

import type { JSX } from "preact";
import { t, tw } from "../lib/i18n.js";
import { placeItem } from "../lib/route.js";
import { useComfyHealth } from "../state/comfy.js";
import { Settings } from "../panels/settings/settings.js";
import { ActivityRail } from "../panels/activity/activity.js";
import { JobsBar } from "../panels/jobs/jobs.js";
import { RecipeLineWatch } from "../panels/jobs/recipe_line.js";
import { LogDock } from "../panels/log/log.js";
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
  const isInSettings = shell.settingsPage.isOpen;
  return (
    <div class={"shell" + (isInSettings ? " in-settings" : "")}>
      <TitleBar shell={shell} />
      <ShellDialogs shell={shell} gameLabel={gameLabel} />
      {isInSettings && <SettingsPlace shell={shell} back={backWords(isProjectShown, railPlace)} />}
      {/* The landing page lists the projects itself, so tabs above it would only repeat it. */}
      {core.projects.hasFolder !== false && <ProjectTabs core={core} actions={shell.actions} tabs={tabs} />}
      <div class="shell-body">
        {isProjectShown && <PlacesRail place={railPlace} onPlace={shell.actions.goPlace}
          badges={railBadges(core.projects.studio, shell.review.toReview)} />}
        <div class="shell-col">
          <ProjectHead shell={shell} />
          <main>
            <div class="work-main">
              <PlaceView shell={shell} gameLabel={gameLabel ?? null} />
            </div>
            {isProjectShown && core.activity.isPinned && <ShellActivityRail shell={shell} />}
            {isProjectShown && core.jobsRail.isPinned && <ShellJobsBar shell={shell} />}
          </main>
          {shell.logDock.isShown && <LogDock open={shell.logDock.isOpen} project={core.projects.studio?.folder ?? null}
            onClose={() => shell.logDock.setOpen(false)}
            onOpenBoard={(boardId) => { showOnBoard(boardId, []); shell.actions.goPlace("board"); }} />}
        </div>
      </div>
      {isProjectShown &&
        <div class="rail-layer">
          {!core.activity.isPinned && <ShellActivityRail shell={shell} />}
          {!core.jobsRail.isPinned && <ShellJobsBar shell={shell} />}
        </div>}
      <SessionDialogs shell={shell} />
      <RecipeLineWatch isOn={isProjectShown} />
    </div>
  );
}

type ShellPartProps = { shell: Shell };

// What the settings page's way back says: the place it goes back to, by the name the rail gives
// it; the start page with no game open; "back" alone where the place has no name.
function backWords(isProjectShown: boolean, railPlace: string | null): string {
  if (!isProjectShown) return t("back to start");
  const item = railPlace ? placeItem(railPlace) : undefined;
  return item ? t("back to {place}", { place: tw(item.label) }) : t("back");
}

// The settings page over the place: its section follows the address and the address it.
function SettingsPlace({ shell, back }: ShellPartProps & { back: string }): JSX.Element | null {
  const { settingsPage, core } = shell;
  const { recheck: recheckComfy } = useComfyHealth();
  if (!settingsPage.settings) return null;
  return (
    <Settings settings={settingsPage.settings} section={settingsPage.section} back={back}
      onChanged={(saved) => { settingsPage.setSettings(saved); recheckComfy(); }}
      onSection={settingsPage.showSection} onClose={settingsPage.close}
      onPalette={() => core.asks.setPaletteOpen(true)} />
  );
}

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
    <ActivityRail version={core.projects.version} pinned={activity.isPinned} open={activity.isPinned ? undefined : activity.isOpen}
      onPin={activity.flipPin} onClose={activity.close} onJump={handleJump} />
  );
}

// The jobs bar, on the same edge: docked when it is the one pinned, else a drawer over the page.
function ShellJobsBar({ shell }: ShellPartProps): JSX.Element {
  const { jobsRail, activity } = shell.core;
  return (
    <JobsBar rows={shell.jobs.rows} pinned={jobsRail.isPinned} open={jobsRail.isPinned ? undefined : jobsRail.isOpen}
      onPin={jobsRail.flipPin} onClose={jobsRail.close} onHistory={() => { if (!activity.isShown) activity.show(); }} />
  );
}
