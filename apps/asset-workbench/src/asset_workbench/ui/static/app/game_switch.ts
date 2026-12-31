// Another game chosen (the game's menu, the palette, a card of the games page): a game that already
// has a window shows that window; otherwise it opens where settings › window says, or the question
// asks (*this window*, *new window*; app/game_window_dialog.tsx). In the desktop window the shell
// is told (lib/shell.ts) and does both, this window included; in a browser a new window is a new
// tab and this window loads the game.

import { gameAddress } from "../lib/api.js";
import { gameWindowChoice, gamesInWindows } from "../lib/game_window.js";
import { inDesktopWindow, loadGameHere, openGameWindow, showGamesWindow } from "../lib/shell.js";
import { coverUntilLeft } from "../lib/boot.js";
import { openingTextOf } from "../shared/game_names.js";
import type { ShellCore } from "./core.js";

export type GameWhere = "here" | "new";
// The question's game: its id and its name.
export type GameWindowAsk = { id: string; label: string };
type OpenHere = (id: string, step?: string | null) => void;

// The game `id` opened where `where` says.
export function openGameIn(id: string, where: GameWhere, openHere: OpenHere, step?: string | null): void {
  if (where === "new") {
    if (inDesktopWindow()) openGameWindow(id);
    else window.open(gameAddress(id), "_blank", "noopener");
    return;
  }
  // The desktop shell loads /games/<id>/ into this window itself (it cannot read a window's address).
  if (inDesktopWindow()) { coverUntilLeft(openingTextOf(id)); loadGameHere(id); }
  else openHere(id, step);
}

// The way into another game, asking when nothing was remembered.
export async function switchGame(core: ShellCore, openHere: OpenHere, game: GameWindowAsk, step?: string | null): Promise<void> {
  if (game.id === core.activeId) return;
  if (inDesktopWindow() && (await gamesInWindows()).has(game.id)) { openGameWindow(game.id); return; }
  const choice = gameWindowChoice();
  if (choice === "ask") core.asks.setGameWindowAsk(game);
  else openGameIn(game.id, choice, openHere, step);
}

// *all games…*: the games window in the desktop, the games page in a new tab in a browser.
export function showAllGames(): void {
  if (inDesktopWindow()) showGamesWindow();
  else window.open("/", "_blank", "noopener");
}
