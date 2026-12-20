// The game's menu (TODO canvas 2026-12-19, w1; ADR 0009, answer 6): the first part of the title
// bar's middle, "fox girl ›". *this game*: its name and its sources; *other games*: each opens in
// its own window, the one it has shown, or asks (app/game_switch.ts); then a folder, frames or
// a video, and *all games…*, the games window (a new tab of the games page in a browser).

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { agoText, folderName } from "../lib/format.js";
import { t } from "../lib/i18n.js";
import * as api from "../lib/api.js";
import { useGamesInWindows } from "../lib/game_window.js";
import { useBanner } from "../ui/banner.js";
import { MenuButton } from "../ui/menus.js";
import { IconChevronRight } from "../ui/icons.js";
import { NameDialog } from "../shared/name_dialog.js";
import { CLI_ID } from "./steps.js";
import { showAllGames } from "./game_switch.js";
import type { ShellCore } from "./core.js";
import type { ShellActions } from "./navigation.js";
import type { ProjectEntry } from "./projects.js";

export type GameNamed = { id: string; label: string; path: string };

// The open game as the shell names it; a folder opened from the command line is on no list, and
// a drive-root game has no folder name, so it falls back to its path.
export function shownGameOf(core: ShellCore): GameNamed | null {
  const { entries, studio } = core.projects;
  const entry = entries.find((one) => one.id === core.activeId);
  if (entry) return { id: entry.id, label: entry.label || folderName(entry.path) || entry.path, path: entry.path };
  return studio ? { id: CLI_ID, label: folderName(studio.folder) || studio.folder, path: studio.folder } : null;
}

// What an other game's row says: shown in a window already, or when it was last opened.
function otherGameItem(entry: ProjectEntry, isInWindow: boolean): MenuItem {
  const when = agoText(entry.last_opened);
  return {
    id: "game:" + entry.id, label: entry.label || folderName(entry.path), group: t("other games"),
    desc: isInWindow ? t("its window is open · show it") : when ? t("opened {when}", { when }) : entry.path,
  };
}

function menuItems(core: ShellCore, game: GameNamed, inWindows: Set<string>): MenuItem[] {
  const others = core.projects.entries.filter((entry) => entry.id !== game.id);
  return [
    ...(game.id === CLI_ID ? [] : [{ id: "rename", label: t("rename…"), group: t("this game"), desc: t("the name in its window and in lists; the folder stays") }]),
    { id: "sources", label: t("sources…"), group: t("this game"), desc: t("its folder and the footage it reads") },
    ...others.map((entry) => otherGameItem(entry, inWindows.has(entry.id))),
    "divider",
    { id: "open", label: t("open a folder…"), desc: t("a folder becomes a game, or opens as one") },
    { id: "frames", label: t("start from frames or video…"), desc: t("skip the make steps") },
    { id: "games", label: t("all games…"), desc: t("every game, and which has a window") },
  ];
}

type GameMenuProps = { core: ShellCore; actions: ShellActions; game: GameNamed };

export function GameMenu({ core, actions, game }: GameMenuProps): JSX.Element {
  const [isRenaming, setRenaming] = useState(false);
  const inWindows = useGamesInWindows(core.projects.entries.length);
  const handlePick = (id: string): void => {
    if (id === "rename") setRenaming(true);
    else if (id === "sources") core.asks.setSourcesAsk({ adding: false });
    else if (id === "open" || id === "frames") actions.addProject(id === "frames" ? "frames" : "idea");
    else if (id === "games") showAllGames();
    else {
      const entry = core.projects.entries.find((one) => "game:" + one.id === id);
      if (entry) actions.switchGame({ id: entry.id, label: entry.label || folderName(entry.path) });
    }
  };
  return (
    <>
      <MenuButton className="game-crumb" name={game.label} title={t("this game: its name, its sources, other games")}
        label={<><b class="game-crumb-name">{game.label}</b><IconChevronRight size="sm" className="crumb-sep" /></>}
        items={menuItems(core, game, inWindows)} onPick={handlePick} />
      {isRenaming && <RenameGame game={game} onDone={core.projects.refresh} onClose={() => setRenaming(false)} />}
    </>
  );
}

type RenameGameProps = { game: GameNamed; onDone: () => void; onClose: () => void };

// "rename…": the name in the game's window and in every list; its folder stays as it is.
function RenameGame({ game, onDone, onClose }: RenameGameProps): JSX.Element {
  const showBanner = useBanner();
  const rename = (label: string) => api.projects.rename(game.id, label).then((entry) => {
    showBanner.done(t("the game is called {name} now; its folder stays", { name: entry.label }));
    onDone();
  });
  return <NameDialog title={t("rename {game}", { game: game.label })} label={t("game name")} max={80} value={game.label}
    yes={t("rename")} onYes={rename} onClose={onClose} />;
}
