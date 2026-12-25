// What a game is called where only its work folder is known (a catalog link, the log): the name it
// has on the games list. A Godot game's work is its project's smidja/ (ADR 0006), so the folder's
// own name would call every one of them the same.

import { folderName, gameName } from "../lib/format.js";
import { sameFolder } from "../lib/system.js";

type ListedGame = Answer<"listProjects">["entries"][number];

let listed: ReadonlyArray<ListedGame> = [];

// The shell read the games list (app/projects.ts).
export function rememberGames(games: ReadonlyArray<ListedGame>): void {
  listed = games;
}

// A folder of no listed game is named by itself.
export function gameNameAt(work: string | null | undefined): string {
  const game = work ? listed.find((entry) => sameFolder(entry.work_root ?? entry.path, work)) : undefined;
  return game ? gameName(game) : folderName(work);
}
