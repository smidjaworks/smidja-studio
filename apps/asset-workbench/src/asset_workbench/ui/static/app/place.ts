// Which place of the rail is shown, and the shell's asks: the open dialog, the open game's
// sources dialog, where another game opens, the ctrl+K palette and the visit count a place is drawn afresh by.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { isPlace, SETTINGS_PLACE, setHashParams, useHashParam } from "../lib/route.js";
import { useKeymap } from "../lib/keymap.js";
import type { Start } from "./start.js";
import type { Door, GodotAsk } from "./open_game.js";
import type { GameWindowAsk } from "./game_switch.js";

// The rail's places. "projects" stands for generate and compose, the open project's steps:
// which of the two is lit follows the step shown. The assets, the prompts and the catalog
// are shared by every project and open with one or without.
export function usePlace(start: Start) {
  // An address to settings names no place: the page is over whichever place the game resumes on.
  const [place, setPlaceNow] = useState(start.route && start.route.place !== SETTINGS_PLACE ? start.route.place : "projects");
  // Only a place the router knows opens: one turned off (settings › features) is not there.
  const setPlace = (next: string) => { if (isPlace(next)) setPlaceNow(next); };
  return {
    place, setPlace,
    isCatalogOpen: place === "catalog",
    isInProjects: place === "projects",
    setLibraryOpen: (isOn: boolean) => setPlace(isOn ? "assets" : "projects"),
  };
}

export type Place = ReturnType<typeof usePlace>;

export function useShellAsks() {
  // The open dialog, when it is up: "idea" or "frames", the door it was opened by.
  const [openAsk, setOpenAsk] = useState<Door | null>(null);
  // A Godot project picked to open whose .gitignore is asked about first.
  const [godotAsk, setGodotAsk] = useState<GodotAsk | null>(null);
  // The open game's sources dialog ({ adding } opens it on the folder browser), when it is up.
  const [sourcesAsk, setSourcesAsk] = useState<{ adding: boolean } | null>(null);
  // Another game chosen, asked where it opens: this window or a new one (app/game_switch.ts).
  const [gameWindowAsk, setGameWindowAsk] = useState<GameWindowAsk | null>(null);
  // The ctrl+K palette, open or not; `visit` is up each time it opens a place on something, so
  // that place is drawn again and reads what it was asked to show from the address.
  const [isPaletteOpen, setPaletteOpen] = useState(false);
  // What the palette opens on: a file's path, from the address's `?find=` (the Godot addon's *find*).
  // `count` is up with each ask, so the palette starts afresh on the same path asked for again.
  const [paletteStart, setPaletteStart] = useState({ text: "", count: 0 });
  const find = useHashParam("find");
  useEffect(() => {
    if (!find) return;
    setPaletteStart(({ count }) => ({ text: find, count: count + 1 }));
    setPaletteOpen(true);
    setHashParams({ find: null });
  }, [find]);
  const closePalette = (): void => { setPaletteOpen(false); setPaletteStart((held) => ({ ...held, text: "" })); };
  const [visit, setVisit] = useState(0);
  // ctrl+K (cmd+K) opens the palette from anywhere, a field included; a dialog open over the page
  // hears its keys first, so it stays the dialog's.
  useKeymap("shell", {
    palette: (event) => {
      event.preventDefault();
      if (isPaletteOpen) closePalette();
      else setPaletteOpen(true);
    },
  }, { typing: true });
  return {
    openAsk, setOpenAsk, godotAsk, setGodotAsk, sourcesAsk, setSourcesAsk, gameWindowAsk, setGameWindowAsk, isPaletteOpen, setPaletteOpen, paletteStart, closePalette, visit,
    revisit: () => setVisit((count) => count + 1),
  };
}

export type ShellAsks = ReturnType<typeof useShellAsks>;
