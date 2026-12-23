// What every part that reads the game export's remembered options must agree on: the dialog that keeps
// them (stages/catalog/game_export.tsx), the licences tab, a level's export, and on the server the
// Godot sync (features/catalog/exports/godot_sync.py), which reads the same preference. The
// defaults are each reader's own: the licences check asks for every sheet on purpose.

export const EXPORT_PREF = "export.game";
// The names the exported files get until another pattern is typed.
export const ID_PATTERN = "{character}/{variation}/{animation}_{direction}";
// Whether a variation's sheets go each to its own folder, or the base's alone go.
export const VARIATION_IDS = ["each", "base_only"] as const;
