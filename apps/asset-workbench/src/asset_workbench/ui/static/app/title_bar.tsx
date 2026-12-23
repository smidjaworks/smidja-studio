// The title bar: the mark, then in the middle where the window stands, "fox girl › render › tab 1"
// (TODO canvas 2026-12-19, w1 and ok-b2): the game's name opens its menu (app/game_menu.tsx), the
// rest is the search and opens the ctrl+K palette (the games page has the search alone); then the actions grouped by scope, left to right, with a rule between groups:
// the jobs pill (it opens the jobs page) and the project's history, the log (when settings › log
// turns it on), then the app (dark mode and settings). While settings is shown
// (app/settings_dialog.ts) the gear is pressed. What the workbench watches is the status bar's,
// at the window's foot (app/shell_status_bar.tsx). In the desktop window the bar is the window's
// caption too (desktop look canvas 2026-12-04, T5): it drags the window, and the window's own
// buttons end it (WindowControls).

import type { JSX } from "preact";
import { badgeText } from "../lib/format.js";
import { t, tn } from "../lib/i18n.js";
import { firstKeyOf } from "../lib/keymap.js";
import { CommandSearch } from "../ui/command_search.js";
import { IconButton } from "../ui/icon_button.js";
import { IconClock, IconGear, IconMoon, IconTerminal } from "../ui/icons.js";
import { WindowControls } from "../ui/window_controls.js";
import { JobsPill } from "../state/jobs_pill.js";
import { useEffect } from "../vendor/hooks.module.js";
import { sayShownGame } from "../lib/game_window.js";
import { GameMenu, shownGameOf } from "./game_menu.js";
import { whereCrumbs } from "./title_where.js";
import type { Shell } from "./shell.js";

type TitleBarProps = { shell: Shell };

export function TitleBar({ shell }: TitleBarProps): JSX.Element {
  const { core } = shell;
  const isProjectShown = core.projects.hasFolder === true;
  const game = isProjectShown ? shownGameOf(core) : null;
  // Other windows ask which games have a window (lib/game_window.ts).
  useEffect(() => { sayShownGame(game?.id ?? null); }, [game?.id]);
  const search = <CommandSearch keys={firstKeyOf("shell", "palette")} onOpen={() => core.asks.setPaletteOpen(true)}
    where={game ? whereCrumbs(shell) : []} />;
  return (
    <header class="title-bar">
      <img class="app-mark" src="/logo.svg" alt="" />
      <span class="title">smidja studio</span>
      <span class="grow"></span>
      {game ? <span class="title-where"><GameMenu core={core} actions={shell.actions} game={game} />{search}</span> : search}
      <span class="grow"></span>
      {isProjectShown && <JobsPill counts={shell.jobs.counts} isOpen={shell.jobsPage.isShown}
        onToggle={shell.jobsPage.isShown ? shell.jobsPage.back : shell.jobsPage.open} />}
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
      <button type="button" class={"activity-btn" + (activity.isShown ? " on" : "")} aria-pressed={activity.isShown}
        title={activity.isPinned ? t("unpin the history bar") : t("recent history")}
        aria-label={t("history") + (unseen ? t(", {n} new", { n: unseen }) : "")}
        onClick={activity.toggle}>
        <IconClock size="md" />
        <span class="activity-label">{t("history")}</span>
        {unseen > 0 && <span class="activity-badge mono">{badgeText(unseen)}</span>}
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
      <button type="button" class={"activity-btn log-btn" + (isOpen ? " on" : "")} aria-pressed={isOpen}
        title={isOpen ? t("close the log") : t("the log: what changed, and what was sent to ComfyUI and the LLM")}
        aria-label={t("log") + (errors ? tn(errors, ", {n} new error", ", {n} new errors") : "")}
        onClick={() => setOpen(!isOpen)}>
        <IconTerminal size="md" />
        <span class="activity-label">{t("log")}</span>
        {errors > 0 && <span class="activity-badge mono error">{badgeText(errors)}</span>}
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
      <IconButton icon={IconMoon} className="bar-icon" aria-pressed={theme.dark} onClick={theme.toggleDark} label={t("dark mode")}
        hint={theme.dark ? t("dark mode on — turn off for your theme (settings › appearance)") : undefined} />
      <IconButton icon={IconGear} className="bar-icon" label={t("settings")} aria-pressed={settingsDialog.isOpen}
        onClick={handleSettings} />
    </span>
  );
}
