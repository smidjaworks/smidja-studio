// Where another game opens (ADR 0009, answer 1): asked each time, as IntelliJ asks (*this window*,
// *new window*), unless *remember my choice* was ticked; settings › window changes a remembered
// choice back. Kept as a global pref, as it belongs to no game. And which games have a window
// now: every page says its game on a BroadcastChannel and answers who asks, so a game that
// already has a window is shown, not asked about (the desktop's windows share one origin).

import { useEffect, useState } from "../vendor/hooks.module.js";
import { pref, setPref } from "./prefs.js";
import { inDesktopWindow } from "./shell.js";

export type GameWindowChoice = "ask" | "here" | "new";

const KEY = "shell.open_game_in";
const listeners = new Set<() => void>();
const isChoice = (value: unknown): boolean => value === "ask" || value === "here" || value === "new";

export const gameWindowChoice = (): GameWindowChoice => pref<GameWindowChoice>(KEY, "ask", isChoice);

export function setGameWindowChoice(choice: GameWindowChoice): void {
  setPref(KEY, choice, { scope: "global" });
  listeners.forEach((listener) => listener());
}

// The choice as it stands, drawn again whenever it changes.
export function useGameWindowChoice(): GameWindowChoice {
  const [, setTurn] = useState(0);
  useEffect(() => {
    const listener = (): void => setTurn((turn) => turn + 1);
    listeners.add(listener);
    return () => { listeners.delete(listener); };
  }, []);
  return gameWindowChoice();
}

type WindowsSaid = { ask: true } | { game: string };

const channel: BroadcastChannel | null = typeof BroadcastChannel === "undefined" ? null : new BroadcastChannel("smidja.windows");
// The game this page shows; null on the games page.
let shown: string | null = null;

channel?.addEventListener("message", (event: MessageEvent<WindowsSaid>) => {
  if ("ask" in event.data && shown) channel.postMessage({ game: shown });
});

export function sayShownGame(id: string | null): void {
  shown = id;
}

// How long the other pages have to answer: they are in the same process, so a moment.
const ANSWER_WAIT = 120;

// The games other windows of the desktop show now (not this one's). A browser's tabs share a game
// freely (ADR 0009, answer 5), and none can be brought to the front, so there it is none.
export function gamesInWindows(): Promise<Set<string>> {
  if (!channel || !inDesktopWindow()) return Promise.resolve(new Set());
  const heard = new Set<string>();
  const hear = (event: MessageEvent<WindowsSaid>): void => { if ("game" in event.data) heard.add(event.data.game); };
  channel.addEventListener("message", hear);
  channel.postMessage({ ask: true });
  return new Promise((resolve) => setTimeout(() => { channel.removeEventListener("message", hear); resolve(heard); }, ANSWER_WAIT));
}

// The same, kept for a menu or a page: asked again whenever `turn` changes and when this window
// comes to the front (another may have opened or closed meanwhile).
export function useGamesInWindows(turn: unknown): Set<string> {
  const [games, setGames] = useState<Set<string>>(new Set());
  useEffect(() => {
    const ask = (): void => { gamesInWindows().then(setGames).catch(() => {}); };
    ask();
    window.addEventListener("focus", ask);
    return () => window.removeEventListener("focus", ask);
  }, [turn]);
  return games;
}
