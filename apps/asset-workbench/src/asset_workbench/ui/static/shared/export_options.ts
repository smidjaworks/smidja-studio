// What every part that reads the game export's remembered options must agree on: the dialog that keeps
// them (shared/game_export/), the Godot tab's switch, the licences tab, a level's export, and on the
// server the Godot sync (features/catalog/exports/godot_sync.py), which reads the same preference. The
// defaults are each reader's own: the licences check asks for every sheet on purpose.

import { flushPrefs, ownPref, setPref } from "../lib/prefs.js";

export const EXPORT_PREF = "export.game";
// The names the exported files get until another pattern is typed.
export const ID_PATTERN = "{character}/{variation}/{animation}_{direction}";
// Whether a variation's sheets go each to its own folder, or the base's alone go.
export const VARIATION_IDS = ["each", "base_only"] as const;

type Kept = { sounds?: unknown };

// Whether the sounds and the recorded lines go: on until this game said no. Another game's no is not
// this one's, as the sync reads only the game's own.
export const soundsGo = (): boolean => ownPref<Kept>(EXPORT_PREF)?.sounds !== false;

// The same choice made outside the dialog. The preference is kept whole, so the rest of this game's goes
// along; another game's never does, or the sync would name the files as that one. Kept once answered.
export function keepSoundsGo(isOn: boolean): Promise<void> {
  setPref(EXPORT_PREF, { ...ownPref<Kept>(EXPORT_PREF), sounds: isOn });
  return flushPrefs();
}
