// The title bar: the mark and the open game's folder, the search in the middle (it opens the
// ctrl+K palette), then the actions grouped by scope, left to right, with a rule between groups:
// the jobs pill (the jobs bar's button) and the project's history, the log (when settings › log
// turns it on), then the app (dark mode and settings). While settings is shown
// (app/settings_dialog.ts) the gear is pressed. What the workbench watches is the status bar's,
// at the window's foot (app/shell_status_bar.tsx). In the desktop window the bar is the window's
// caption too (desktop look canvas 2026-12-04, T5): it drags the window, and the window's own
// buttons end it (WindowControls).

import type { JSX } from "preact";
import { folderName } from "../lib/format.js";
import { t, tn } from "../lib/i18n.js";
import { firstKeyOf } from "../lib/keymap.js";
import { CommandSearch } from "../ui/command_search.js";
import { IconClock, IconGear, IconMoon, IconTerminal } from "../ui/icons.js";
import { WindowControls } from "../ui/window_controls.js";
import { JobsPill } from "../state/jobs_pill.js";
import type { Shell } from "./shell.js";

type TitleBarProps = { shell: Shell };

export function TitleBar({ shell }: TitleBarProps): JSX.Element {
  const { core } = shell;
  const { studio, hasFolder } = core.projects;
  const isProjectShown = hasFolder === true;
  return (
    <header class="title-bar">
      <img class="app-mark" src="./logo.svg" alt="" />
      <span class="title">smidja studio</span>
      {isProjectShown && studio && <span class="subtitle" title={studio.folder}>{folderName(studio.folder)}</span>}
      <span class="grow"></span>
      <CommandSearch keys={firstKeyOf("shell", "palette")} onOpen={() => core.asks.setPaletteOpen(true)} />
      <span class="grow"></span>
      {isProjectShown && <JobsPill counts={shell.jobs.counts} isOpen={core.jobsRail.isShown || shell.jobsPage.isShown} isPinned={core.jobsRail.isPinned}
        onToggle={shell.jobsPage.isShown ? shell.jobsPage.back : core.jobsRail.toggle} />}
      {isProjectShown && <ActivityButton shell={shell} />}
      {shell.logDock.isShown && <LogButton shell={shell} />}
      <AppButtons shell={shell} />
      <WindowControls />
    </header>
  );
}

// History (the code's "activity" rail): open or pinned, and how many events are new. What runs
// now is the jobs pill's to say, not this button's.
function ActivityButton({ shell }: TitleBarProps): JSX.Element {
  const { activity } = shell.core;
  const { unseen } = shell;
  return (
    <>
      <button class={"activity-btn" + (activity.isShown ? " on" : "")} aria-pressed={activity.isShown}
        title={activity.isPinned ? t("unpin the history bar") : t("recent history")}
        aria-label={t("history") + (unseen ? t(", {n} new", { n: unseen }) : "")}
        onClick={activity.toggle}>
        <IconClock size="md" />
        <span class="activity-label">{t("history")}</span>
        {unseen > 0 && <span class="activity-badge mono">{unseen > 9 ? "9+" : unseen}</span>}
      </button>
      <span class="bar-rule" aria-hidden="true"></span>
    </>
  );
}

// The log: open or not, and how many errors came since it was open.
function LogButton({ shell }: TitleBarProps): JSX.Element {
  const { isOpen, setOpen, errors } = shell.logDock;
  return (
    <>
      <button class={"activity-btn log-btn" + (isOpen ? " on" : "")} aria-pressed={isOpen}
        title={isOpen ? t("close the log") : t("the log: what changed, and what was sent to ComfyUI and the LLM")}
        aria-label={t("log") + (errors ? tn(errors, ", {n} new error", ", {n} new errors") : "")}
        onClick={() => setOpen(!isOpen)}>
        <IconTerminal size="md" />
        <span class="activity-label">{t("log")}</span>
        {errors > 0 && <span class="activity-badge mono error">{errors > 9 ? "9+" : errors}</span>}
      </button>
      <span class="bar-rule" aria-hidden="true"></span>
    </>
  );
}

// Dark mode, and settings. The gear is pressed while settings is shown, and pressing it again goes
// back to where it was opened from. A newer version is the status bar's to tell of.
function AppButtons({ shell }: TitleBarProps): JSX.Element {
  const { theme, settingsDialog } = shell;
  const handleSettings = (): void => {
    if (settingsDialog.isOpen) settingsDialog.close();
    else settingsDialog.open(null);
  };
  return (
    <span class="bar-group">
      <button class="icon-btn bar-icon" aria-pressed={theme.dark} onClick={theme.toggleDark}
        aria-label={t("dark mode")} title={theme.dark ? t("dark mode on — turn off for your theme (settings › appearance)") : t("dark mode")}>
        <IconMoon size="md" />
      </button>
      <button class="icon-btn bar-icon" title={t("settings")} aria-label={t("settings")} aria-pressed={settingsDialog.isOpen}
        onClick={handleSettings}>
        <IconGear size="md" />
      </button>
    </span>
  );
}
