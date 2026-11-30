// What the ctrl+K palette can do from anywhere: the places, the open project's steps, the app's
// own switches (the guide among them: its drawer, and its place) and every settings tab. An entry of a place turned off is tagged with its feature,
// and the palette leaves it out (lib/commands.ts).

import { useCommands } from "../lib/commands.js";
import type { Command } from "../lib/commands.js";
import { folderName } from "../lib/format.js";
import { t, tw, w } from "../lib/i18n.js";
import { isPlace, navItems } from "../lib/route.js";
import { openJobsPage } from "./jobs_page.js";
import { GUIDE_HOME, openGuide } from "../lib/guide_link.js";
import { TABS } from "../stages/catalog/state.js";
import { askImport } from "../stages/assets/import_ask.js";
import { PAGES as SETTINGS_PAGES } from "../panels/settings/settings.js";
import { STEPS, placeOfHalf } from "./steps.js";
import type { ShellCore } from "./core.js";
import type { ShellActions } from "./navigation.js";
import type { LogDockState } from "./activity.js";
import type { SettingsDialogState } from "./settings_dialog.js";

// What the palette says for each settings section (panels/settings/sections.ts names them by id).
const SETTINGS_NAMES: Record<string, string> = {
  connections: w("ComfyUI, the LLM and web search: whether each answers"),
  comfyui: w("ComfyUI host"), llm: w("LLM provider, key and model"), web_search: w("web search provider, and its key or address"),
  library: w("assets folder"),
  programs: w("programs images open in"), appearance: w("theme and language"), palettes: w("saved palettes: rename, remove, import"), keys: w("what each key does; change a key"),
  behaviour: w("sizes, steps and delays of the places"), log: w("the log button"),
};

// The rail's places, and the catalog's tabs. The guide is offered beside the drawer, under app.
function placeCommands(core: ShellCore, actions: ShellActions): Command[] {
  const places: Command[] = navItems().filter((item) => item.id !== "guide").map((item) => ({
    id: item.id, label: tw(item.label), detail: tw(item.title), experimental: item.experimental,
    run: () => actions.goPlace(item.id),
  }));
  return places.concat(TABS.map(([id, name]) => ({
    id: "catalog:" + id, feature: "catalog", label: t("catalog › {tab}", { tab: tw(name) }), detail: t("catalog"),
    run: () => { core.catalog.setTab(id); core.place.setPlace("catalog"); },
  })));
}

// The open project's steps, its two rails (history and jobs), and the jobs page: no place of the
// rail, but opened from here as one.
function projectCommands(core: ShellCore, actions: ShellActions, blocked: ReadonlySet<string>): Command[] {
  return STEPS.map((step): Command => ({
    id: step.id, feature: placeOfHalf(step.half), label: t("go to {step}", { step: tw(step.name) }),
    detail: t("{place} step", { place: tw(placeOfHalf(step.half)) }),
    disabled: blocked.has(step.id),
    run: () => { core.place.setPlace("projects"); core.steps.setStage(core.activeId, step.id); },
  })).concat([{
    id: "activity", label: core.activity.isShown ? t("close history") : t("show history"), detail: t("title bar"),
    run: core.activity.toggle,
  }, {
    id: "jobs", label: core.jobsRail.isShown ? t("close jobs") : t("show jobs"), detail: t("title bar"),
    run: core.jobsRail.toggle,
  }, {
    id: "jobs-page", label: t("jobs"), detail: t("every job, full width"), key: "shell.jobsPage", run: () => openJobsPage(core, actions),
  }]);
}

type ShellCommandsOptions = {
  core: ShellCore;
  actions: ShellActions;
  isDark: boolean;
  toggleDark: () => void;
  logDock: LogDockState;
  settingsDialog: SettingsDialogState;
  blocked: ReadonlySet<string>;
};

export function useShellCommands({ core, actions, isDark, toggleDark, logDock, settingsDialog, blocked }: ShellCommandsOptions): void {
  const { studio, hasFolder } = core.projects;
  useCommands("places", placeCommands(core, actions));
  useCommands(studio ? t("in {folder}", { folder: folderName(studio.folder) }) : t("game"),
    hasFolder === true ? projectCommands(core, actions, blocked) : []);
  useCommands(t("app"), [
    { id: "open", label: t("open a folder…"), detail: t("a folder becomes a game"), run: () => actions.addProject("idea") },
    { id: "frames", label: t("start from frames or video…"), detail: t("skip the make steps"), run: () => actions.addProject("frames") },
    ...(studio ? [{
      id: "import-assets", label: t("import into assets"), detail: t("pictures and sounds from disk, kept at once"),
      run: () => { actions.goPlace("assets"); askImport(); },
    }] : []),
    { id: "dark", label: isDark ? t("dark mode off") : t("dark mode on"), detail: t("title bar"), run: toggleDark },
    { id: "guide", label: t("open the guide"), detail: t("the docs and the guide, in a drawer"), run: () => openGuide(GUIDE_HOME) },
    ...(isPlace("guide") ? [{
      id: "guide-place", label: t("go to the guide"), detail: t("the docs and the guide's runs, as a place"), run: () => actions.goPlace("guide"),
    }] : []),
    ...(logDock.isShown ? [{
      id: "log", label: logDock.isOpen ? t("close the log") : t("open the log"), detail: t("title bar"),
      run: () => logDock.setOpen(!logDock.isOpen),
    }] : []),
  ]);
  useCommands(t("settings"), SETTINGS_PAGES.map(({ id, name, feature }) => ({
    id, feature, label: t("settings › {tab}", { tab: tw(name) }), detail: tw(SETTINGS_NAMES[id] || id),
    run: () => settingsDialog.open(id),
  })));
}
