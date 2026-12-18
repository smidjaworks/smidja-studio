// The shell's state, built up in the order its parts depend on one another (and in which their
// effects run): the settings (and their page) and the place, the rail and the log, the games, the open project's
// step and pipeline, the actions that move between them, the address, the generate tabs, the
// review count, the guide drawer and the palette's commands. App (app/app_shell.tsx) only draws what this holds.

import { useEffect, useRef } from "../vendor/hooks.module.js";
import { useTheme } from "../lib/hooks.js";
import { useBanner } from "../ui/banner.js";
import type { Toaster } from "../ui/banner.js";
import * as api from "../lib/api.js";
import { t } from "../lib/i18n.js";
import { useLiveJob, useRenderLine } from "../state/progress.js";
import { OPEN_ITEM_EVENT } from "../shared/history.js";
import { askRun } from "../shared/recipe_run_ask.js";
import { isPlace } from "../lib/route.js";
import { useJobRows } from "../panels/jobs/use_jobs.js";
import type { HistoryNode } from "../shared/history_model.js";
import { useCatalog } from "../stages/catalog/state.js";
import { useEdgeRails, useLogDock, useUnseen } from "./activity.js";
import { guideHere, useGuide } from "./guide.js";
import { useSettingsDialog } from "./settings_dialog.js";
import type { SettingsDialogState } from "./settings_dialog.js";
import { useUpdateNotices } from "./update_notices.js";
import { useProjects } from "./projects.js";
import { usePlace, useShellAsks } from "./place.js";
import { usePipelines, useProjectFollowers, useResume, useStepState } from "./stage.js";
import { useAddressRefs, useHashChange, useOpenAskedProject, useRouteWrite } from "./route_sync.js";
import { shellActions } from "./navigation.js";
import type { ShellActions } from "./navigation.js";
import { reviewOf } from "../shared/run_review.js";
import { useGenerateTabs } from "./generate_tabs.js";
import { useReview } from "./review.js";
import { useShellCommands } from "./commands.js";
import { useJobsPage } from "./jobs_page.js";
import type { JobsPage } from "./jobs_page.js";
import { usePipelineKind, useLastStep } from "./stage_follow.js";
import { blockedSteps } from "./stepper_model.js";
import { CLI_ID } from "./steps.js";
import type { Start } from "./start.js";
import type { ShellCore } from "./core.js";
import type { Projects } from "./projects.js";
import type { Place } from "./place.js";

// The open project's id: as listed, or "cli" for a folder opened from the command line.
function activeIds(projects: Projects) {
  const listedActive = projects.entries.find((entry) => entry.is_active)?.id ?? null;
  return { listedActive, activeId: listedActive ?? (projects.hasFolder === true ? CLI_ID : null) };
}

// A project that has frame sets but never had prompts (one that began as a folder of frames)
// opens on pick, not on the make steps it has no use for.
function isBuildOnly(projects: Projects): boolean {
  const { studio } = projects;
  return (studio?.build?.sets?.length || 0) > 0 && !((studio?.stages?.prompts?.count || 0) > 0);
}

// Another window opened another game (lib/api.ts hears it: a write refused with `project.changed`,
// or the list naming another game than this window shows). The server answers every window for
// the one game it has open, so this window says so and shows that game from here on.
function useGameChanged(projects: Projects, showBanner: Toaster): void {
  const now = useRef({ projects, showBanner });
  now.current = { projects, showBanner };
  useEffect(() => api.onGameChanged(() => {
    now.current.showBanner.warn(t("Another window opened another game. This window shows that game now."), { key: "game-changed", sticky: true });
    now.current.projects.bump();
  }), []);
}

// The parts every action reads: the games, the place, the two rails, the catalog, the address and the step.
function useShellCore(start: Start, place: Place) {
  const showBanner = useBanner();
  const asks = useShellAsks();
  const { activity } = useEdgeRails();
  const projects = useProjects();
  useGameChanged(projects, showBanner);
  const { listedActive, activeId } = activeIds(projects);
  const catalog = useCatalog(place.isCatalogOpen);
  useEffect(() => { if (start.route?.place === "catalog" && start.route.tab) catalog.setTab(start.route.tab); }, []);
  const address = useAddressRefs(start);
  const steps = useStepState(activeId);
  return { showBanner, asks, activity, projects, listedActive, activeId, catalog, address, steps, buildOnly: isBuildOnly(projects) };
}

// The open project's followers, pipeline and resume, the actions, and the address kept in step.
function useOpenProject(start: Start, core: Omit<ShellCore, "pipelines" | "lastStep">, settingsDialog: SettingsDialogState) {
  const { projects, activeId, steps, place } = core;
  const prefsKey = projects.studio ? projects.studio.folder : null;
  const { prefsFor } = useProjectFollowers({
    activeId, prefsKey,
    openStep: (name) => { place.setPlace("projects"); steps.setStage(activeId, name); },
    openPrompts: () => { place.setLibraryOpen(false); steps.setStage(activeId, "prompts"); },
  });
  // The open project's render line, run on the server.
  const renderLine = useRenderLine(projects.studio && activeId ? activeId : null);
  const pipelines = usePipelines(projects.studio, activeId);
  useResume({ start, studio: projects.studio, activeId, isSettled: core.address.isSettled, buildOnly: core.buildOnly, steps, pipelines });
  const lastStep = useRef<Record<string, Record<string, string>>>({});
  const full: ShellCore = { ...core, pipelines, lastStep };
  const actions = shellActions(full);
  useOpenAskedProject(full, actions);
  useRouteWrite(full, settingsDialog);
  useHashChange(full, actions, settingsDialog);
  return { core: full, actions, prefsKey, prefsFor, renderLine };
}

// A step of an item's history opened anywhere (shared/history.tsx) is the shell's to follow.
function useHistoryOpens(openHistoryNode: (node: HistoryNode) => void): void {
  useEffect(() => {
    const handleOpen = (event: Event) => openHistoryNode((event as CustomEvent<HistoryNode>).detail); // the event carries the node
    window.addEventListener(OPEN_ITEM_EVENT, handleOpen);
    return () => window.removeEventListener(OPEN_ITEM_EVENT, handleOpen);
  });
}

// The place under the settings dialog: going to one, from wherever (the palette, a job's "view", a
// notice), closes settings, which is over every place and never one of them.
function placeUnder(place: Place, settingsDialog: SettingsDialogState): Place {
  const setPlace = (next: string): void => { settingsDialog.closeNow(); place.setPlace(next); };
  return { ...place, setPlace, setLibraryOpen: (isOn: boolean) => setPlace(isOn ? "assets" : "projects") };
}

// What runs and what waits, for the title bar's pill and the jobs page (panels/jobs/): a run is
// opened in the recipes place, and a finished render's review in the assets (shared/run_review.ts).
// A button that goes to a place leaves the jobs page by going there; a dialog's reopen, which goes
// nowhere, first goes back to the place the page was opened from, so the dialog opens over it.
function useJobs(core: ShellCore, actions: Pick<ShellActions, "goPlace" | "visitAssets">, reviewTick: number, jobsPage: JobsPage) {
  return useJobRows({
    isOn: core.projects.hasFolder === true, isRecipesOn: isPlace("recipes"),
    leave: () => { if (jobsPage.isShown) jobsPage.back(); },
    onOpenRun: (id) => { askRun(id); actions.goPlace("recipes"); },
    onReview: (jobs) => actions.visitAssets(reviewOf(jobs)), reviewTick,
  });
}

export function useShell(start: Start) {
  const theme = useTheme();
  const settingsDialog = useSettingsDialog(start);
  const place = placeUnder(usePlace(start), settingsDialog);
  const logDock = useLogDock(settingsDialog.settings);
  useUpdateNotices(() => settingsDialog.open("updates"));
  const { job: liveJob } = useLiveJob();
  const partial = useShellCore(start, place);
  const guide = useGuide(partial.activity,
    () => guideHere(place.place, partial.steps.stage, partial.projects.hasFolder === true));
  const unseen = useUnseen(partial.projects.studio ? partial.projects.studio.folder : null, partial.projects.events, partial.activity.isShown);
  const open = useOpenProject(start, { ...partial, place }, settingsDialog);
  const { core, actions } = open;
  const pipelineKind = usePipelineKind(core);
  useLastStep(core);
  const generateTabs = useGenerateTabs(core);
  const review = useReview(core, liveJob, actions.visitAssets);
  const jobsPage = useJobsPage(core, actions);
  const jobs = useJobs(core, actions, review.assetsTick, jobsPage);
  useHistoryOpens(actions.openHistoryNode);
  const blocked = blockedSteps(core.projects.studio, core.pipelines.activePipeline);
  useShellCommands({ core, actions, isDark: theme.dark, toggleDark: theme.toggleDark, logDock, settingsDialog, blocked });
  return { ...open, theme, settingsDialog, logDock, liveJob, jobs, jobsPage, unseen, pipelineKind, generateTabs, review, blocked, guide };
}

export type Shell = ReturnType<typeof useShell>;
