// What a game is called where only its work folder is known (a catalog link, the log): the name it
// has on the games list. A Godot game's work is its project's smidja/ (ADR 0006), so the folder's
// own name would call every one of them the same.

import { folderName, gameName } from "../lib/format.js";
import { sameFolder } from "../lib/system.js";
import { rememberOpenings } from "../lib/boot.js";
import { t } from "../lib/i18n.js";

type ListedGame = Answer<"listProjects">["entries"][number];

let listed: ReadonlyArray<ListedGame> = [];

// What the opening cover says of a game.
export const openingText = (name: string): string => t("opening {name}…", { name });

// The shell read the games list (app/projects.ts).
export function rememberGames(games: ReadonlyArray<ListedGame>): void {
  listed = games;
  rememberOpenings(Object.fromEntries(games.map((game) => [game.id, openingText(gameName(game))])));
}

// The same for a game known by its id, or, new to the list, by its folder.
export function openingTextOf(id: string, folder: string | null = null): string {
  const game = listed.find((entry) => entry.id === id);
  if (game) return openingText(gameName(game));
  return folder ? openingText(folderName(folder)) : t("opening the game…");
}

// A folder of no listed game is named by itself.
export function gameNameAt(work: string | null | undefined): string {
  const game = work ? listed.find((entry) => sameFolder(entry.work_root ?? entry.path, work)) : undefined;
  return game ? gameName(game) : folderName(work);
}
